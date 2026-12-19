import json

import pytest

from download_wikipedia.sources.sqlite_store import CrawlStore


def test_stores_and_reads_compressed_html(tmp_path):
    database = tmp_path / "crawl.sqlite3"
    store = CrawlStore(database)
    body = b"<html><body>Contenido largo de un articulo offline</body></html>" * 20

    store.add_page("Árbol", body, "text/html")

    assert store.get_page("Árbol") == (body, "text/html")
    assert store.get_page("Missing") is None


def test_searches_downloaded_titles_with_limit_and_offset(tmp_path):
    store = CrawlStore(tmp_path / "crawl.sqlite3")
    for title in ["Article Alpha", "Article Beta", "Other"]:
        store.add_page(title, f"<h1>{title}</h1>".encode(), "text/html")

    assert store.search_titles("Article") == ["Article Alpha", "Article Beta"]
    assert store.search_titles("Article", limit=1, offset=1) == ["Article Beta"]
    assert store.search_titles("%") == []


def test_store_migrates_existing_title_checkpoint_table(monkeypatch, tmp_path):
    from download_wikipedia.sources.crawl import enumerate_to_sqlite
    from download_wikipedia.sources import crawl

    response = json.dumps({"query": {"allpages": []}}).encode()
    monkeypatch.setattr(crawl.fetch, "http_get", lambda url: response)
    database = tmp_path / "crawl.sqlite3"
    enumerate_to_sqlite("es", database, batch_size=1)
    store = CrawlStore(database)
    store.add_page("Página", b"html", "text/html")

    assert store.get_page("Página") == (b"html", "text/html")


def test_stored_content_supports_paged_suggestions(tmp_path):
    from download_wikipedia.sources.sqlite_store import CrawlContent

    store = CrawlStore(tmp_path / "crawl.sqlite3")
    for title in ("Article A", "Article B", "Article C"):
        store.add_page(title, b"<html><body>Offline</body></html>")
    content = CrawlContent(store.database)

    assert content.suggest_page("Article", 0, 2) == (
        [("Article A", "Article A"), ("Article B", "Article B")], True
    )
    assert content.suggest_page("Article", 2, 2) == ([ ("Article C", "Article C") ], False)


def test_release_viewer_rejects_sqlite_source(tmp_path):
    from download_wikipedia.server import create_server

    with pytest.raises(ValueError, match="solo puede servir archivos ZIM"):
        create_server(tmp_path / "crawl.sqlite3", "127.0.0.1", 0)
