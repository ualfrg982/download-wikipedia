import json
import sqlite3
import urllib.parse

import pytest

from download_wikipedia.sources import crawl


def test_all_pages_follows_full_continue_object(monkeypatch):
    responses = [
        {
            "continue": {"apcontinue": "Árbol siguiente", "continue": "||"},
            "query": {"allpages": [{"title": "Árbol"}, {"title": "España"}]},
        },
        {"query": {"allpages": [{"title": "Zebra"}]}},
    ]
    urls = []

    def fake_http_get(url):
        urls.append(url)
        return json.dumps(responses.pop(0), ensure_ascii=False).encode("utf-8")

    monkeypatch.setattr(crawl.fetch, "http_get", fake_http_get)

    assert list(crawl.all_pages("es", batch_size=2)) == ["Árbol", "España", "Zebra"]
    first = urllib.parse.parse_qs(urllib.parse.urlparse(urls[0]).query)
    second = urllib.parse.parse_qs(urllib.parse.urlparse(urls[1]).query)
    assert first["apnamespace"] == ["0"] and first["apfilterredir"] == ["nonredirects"]
    assert first["aplimit"] == ["2"]
    assert second["apcontinue"] == ["Árbol siguiente"]
    assert second["continue"] == ["||"]


def test_all_pages_uses_simple_wikipedia_domain_and_limit(monkeypatch):
    urls = []

    def fake_http_get(url):
        urls.append(url)
        return json.dumps({"continue": {"apcontinue": "More", "continue": "||"},
                           "query": {"allpages": [{"title": "First"}, {"title": "Second"}]}}).encode()

    monkeypatch.setattr(crawl.fetch, "http_get", fake_http_get)

    assert list(crawl.all_pages("simple", limit=1)) == ["First"]
    assert urllib.parse.urlparse(urls[0]).netloc == "simple.wikipedia.org"
    assert len(urls) == 1


def test_all_pages_reports_api_errors(monkeypatch):
    monkeypatch.setattr(crawl.fetch, "http_get", lambda url: b'{"error":{"code":"badvalue","info":"invalid namespace"}}')

    with pytest.raises(RuntimeError, match="badvalue.*invalid namespace"):
        list(crawl.all_pages("es"))


def test_all_pages_rejects_malformed_query(monkeypatch):
    monkeypatch.setattr(crawl.fetch, "http_get", lambda url: b'{"query":[]}')

    with pytest.raises(RuntimeError, match="consulta válida"):
        list(crawl.all_pages("es"))


def test_all_pages_rejects_repeated_cursor(monkeypatch):
    response = json.dumps({"continue": {"apcontinue": "same"}, "query": {"allpages": []}}).encode()
    monkeypatch.setattr(crawl.fetch, "http_get", lambda url: response)

    with pytest.raises(RuntimeError, match="repitió.*continue"):
        list(crawl.all_pages("es"))


def test_enumeration_is_saved_atomically_and_resumes_from_cursor(monkeypatch, tmp_path):
    responses = [
        json.dumps({"continue": {"apcontinue": "third", "continue": "||"},
                    "query": {"allpages": [{"title": "First"}, {"title": "Second"}]}}).encode(),
    ]
    requested_urls = []

    def fail_after_first_batch(url):
        requested_urls.append(url)
        if responses:
            return responses.pop(0)
        raise RuntimeError("network unavailable")

    monkeypatch.setattr(crawl.fetch, "http_get", fail_after_first_batch)
    database = tmp_path / "crawl.sqlite3"

    with pytest.raises(RuntimeError, match="network unavailable"):
        crawl.enumerate_to_sqlite("es", database, batch_size=2)

    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT title, category, depth, status FROM pages ORDER BY title"
        ).fetchall() == [("First", None, None, "pending"), ("Second", None, None, "pending")]
        state = db.execute("SELECT continuation, complete FROM crawl_state").fetchone()
        assert json.loads(state[0]) == {"apcontinue": "third", "continue": "||"}
        assert state[1] == 0

    final_response = json.dumps({"query": {"allpages": [{"title": "Third"}]}}).encode()
    monkeypatch.setattr(crawl.fetch, "http_get", lambda url: (requested_urls.append(url), final_response)[1])
    assert crawl.enumerate_to_sqlite("es", database, batch_size=2) == 3
    resumed_params = urllib.parse.parse_qs(urllib.parse.urlparse(requested_urls[-1]).query)
    assert resumed_params["apcontinue"] == ["third"] and resumed_params["continue"] == ["||"]
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT title FROM pages ORDER BY title").fetchall() == [
            ("First",), ("Second",), ("Third",)
        ]
        assert db.execute("SELECT complete FROM crawl_state").fetchone() == (1,)

    monkeypatch.setattr(crawl.fetch, "http_get", lambda url: (_ for _ in ()).throw(AssertionError("no request expected")))
    assert crawl.enumerate_to_sqlite("es", database, batch_size=2) == 3


def test_enumeration_database_rejects_a_different_language(monkeypatch, tmp_path):
    monkeypatch.setattr(crawl.fetch, "http_get", lambda url: b'{"query":{"allpages":[]}}')
    database = tmp_path / "crawl.sqlite3"
    crawl.enumerate_to_sqlite("es", database)

    with pytest.raises(ValueError, match="idioma"):
        crawl.enumerate_to_sqlite("en", database)


@pytest.mark.parametrize("batch_size", [0, 501])
def test_all_pages_rejects_invalid_batch_size(batch_size):
    with pytest.raises(ValueError, match="batch_size"):
        list(crawl.all_pages("es", batch_size=batch_size))


def test_parse_page_requests_rendered_html(monkeypatch):
    requested = []
    payload = {"parse": {"title": "Árbol", "text": "<p>HTML</p>"}}

    def fake_http_get(url):
        requested.append(url)
        return json.dumps(payload, ensure_ascii=False).encode()

    monkeypatch.setattr(crawl.fetch, "http_get", fake_http_get)

    assert crawl.parse_page_html("es", "Árbol") == "<p>HTML</p>".encode()
    query = urllib.parse.parse_qs(urllib.parse.urlparse(requested[0]).query)
    assert urllib.parse.urlparse(requested[0]).netloc == "es.wikipedia.org"
    assert query["action"] == ["parse"]
    assert query["page"] == ["Árbol"]
    assert query["prop"] == ["text"]
    assert query["maxlag"] == ["5"]


def test_download_pending_pages_stores_html_and_records_errors(monkeypatch, tmp_path):
    from download_wikipedia.sources.sqlite_store import CrawlStore

    database = tmp_path / "crawl.sqlite3"
    store = CrawlStore(database)
    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO crawl_state (id, lang) VALUES (1, 'es')")
        db.executemany("INSERT INTO pages (title) VALUES (?)", [("Correcta",), ("No existe",)])
    responses = {
        "Correcta": {"parse": {"title": "Correcta", "text": "<p>Guardada</p>"}},
        "No existe": {"error": {"code": "missingtitle", "info": "Page does not exist"}},
    }
    requested = []

    def fake_http_get(url):
        params = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        title = params["page"][0]
        requested.append(title)
        return json.dumps(responses[title]).encode()

    monkeypatch.setattr(crawl.fetch, "http_get", fake_http_get)
    progress = []
    result = crawl.download_pending_pages(database, progress=lambda done, total: progress.append((done, total)))

    assert result.total == 2 and result.downloaded == 1 and result.failed == 1
    assert requested == ["Correcta", "No existe"]
    assert store.get_page("Correcta") == (b"<p>Guardada</p>", "text/html")
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT status FROM pages WHERE title='Correcta'").fetchone() == ("downloaded",)
        status, error = db.execute("SELECT status, last_error FROM pages WHERE title='No existe'").fetchone()
        assert status == "error" and "missingtitle" in error
    assert progress[-1] == (2, 2)


def test_download_pending_pages_resumes_and_skips_downloaded(monkeypatch, tmp_path):
    from download_wikipedia.sources.sqlite_store import CrawlStore

    database = tmp_path / "crawl.sqlite3"
    store = CrawlStore(database)
    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO crawl_state (id, lang) VALUES (1, 'es')")
        db.executemany("INSERT INTO pages (title) VALUES (?)", [("A",), ("B",)])
    store.add_page("A", b"already downloaded")
    monkeypatch.setattr(
        crawl.fetch, "http_get",
        lambda url: json.dumps({"parse": {"text": "<p>B</p>"}}).encode(),
    )

    result = crawl.download_pending_pages(database)

    assert result.total == 1 and result.downloaded == 1 and result.failed == 0
    assert store.get_page("B") == (b"<p>B</p>", "text/html")


def test_download_stops_on_transport_failure_and_leaves_rest_pending(monkeypatch, tmp_path):
    from download_wikipedia.sources.sqlite_store import CrawlStore

    database = tmp_path / "crawl.sqlite3"
    CrawlStore(database)
    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO crawl_state (id, lang) VALUES (1, 'es')")
        db.executemany("INSERT INTO pages (title) VALUES (?)", [("A",), ("B",)])
    monkeypatch.setattr(
        crawl.fetch, "http_get", lambda url: (_ for _ in ()).throw(RuntimeError("sin red"))
    )

    with pytest.raises(crawl.CrawlRequestError, match="sin red"):
        crawl.download_pending_pages(database)

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT title, status FROM pages ORDER BY title").fetchall() == [
            ("A", "error"), ("B", "pending")
        ]
