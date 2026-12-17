import json
import threading
import urllib.error
import urllib.parse
import urllib.request

import pytest

pytest.importorskip("libzim")

from download_wikipedia import server  # noqa: E402
from download_wikipedia.server import create_server  # noqa: E402


@pytest.fixture
def base(test_zim):
    httpd = create_server(test_zim, "127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def get(url):
    with urllib.request.urlopen(url) as r:
        return r.status, r.headers.get("Content-Type"), r.geturl(), r.read()


def test_shell_has_search_bar(base):
    status, ctype, _, body = get(base + "/")
    assert status == 200 and b'id="q"' in body and "Wikipedia de prueba".encode() in body
    assert b"a.target='_blank'" in body and b"noopener noreferrer" in body
    assert body.index(b"</form>") < body.index(b'id="info"') < body.index(b'id="web"')


def test_page_info_returns_snapshot_date_and_canonical_web_url(base):
    _, ctype, _, body = get(base + "/api/page-info?route=%2Fwiki%2FAlan_Turing")
    info = json.loads(body)
    assert ctype.startswith("application/json")
    assert info["title"] == "Alan Turing"
    assert info["date"] == "2026-01-01"
    assert info["date_scope"] == "zim"
    assert info["web_url"] == "https://es.wikipedia.org/wiki/Alan_Turing"


def test_open_browser_uses_explorer_in_wsl(monkeypatch):
    calls = []
    monkeypatch.setattr(server.platform, "release", lambda: "6.0.0-microsoft-standard-WSL2")
    monkeypatch.setattr(server.shutil, "which", lambda name: "/mnt/c/Windows/explorer.exe")
    monkeypatch.setattr(server.subprocess, "Popen", lambda args, **kwargs: calls.append(args))

    assert server._open_browser("http://localhost:8080/") is True
    assert calls == [["/mnt/c/Windows/explorer.exe", "http://localhost:8080/"]]


def test_open_browser_uses_webbrowser_outside_wsl(monkeypatch):
    calls = []
    monkeypatch.setattr(server.platform, "release", lambda: "6.8.0-linux")
    monkeypatch.setattr(server.shutil, "which", lambda name: None)
    monkeypatch.setattr(server.webbrowser, "open", lambda url, new: calls.append((url, new)) or True)

    assert server._open_browser("http://localhost:8080/") is True
    assert calls == [("http://localhost:8080/", 2)]


def test_home(base):
    _, _, _, body = get(base + "/home")
    assert b"Wikipedia de prueba" in body and b"/wiki/Portada" in body


def test_home_has_search_form(base):
    _, _, _, body = get(base + "/home")
    assert b'<form class="home-search" action="/search" method="get">' in body
    assert b'name="q" type="search"' in body
    assert b">Buscar</button>" in body


def test_article_and_utf8(base):
    status, ctype, _, body = get(base + "/wiki/Alan_Turing")
    assert status == 200 and ctype.startswith("text/html") and "informática".encode() in body


def test_external_link_shows_connection_hint(base):
    _, ctype, _, body = get(base + "/wiki/Portada")
    assert ctype.startswith("text/html")
    assert b'href=\'https://example.org/info\'>Fuente externa</a>' in body
    assert b'a[href^="https://"]{text-decoration:line-through' in body
    assert "requiere conexión".encode() not in body


def test_redirect_entry_goes_to_canonical(base):
    _, _, final_url, body = get(base + "/wiki/Turing")
    assert final_url.endswith("/wiki/Alan_Turing") and b"Alan Turing" in body


def test_css_is_served_with_mimetype(base):
    _, ctype, _, _ = get(base + "/wiki/_mw_/estilo.css")
    assert ctype.startswith("text/css")


def test_404(base):
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/wiki/NoExiste")
    assert e.value.code == 404


def test_suggest(base):
    _, _, _, body = get(base + "/api/suggest?q=" + urllib.parse.quote("alan"))
    data = json.loads(body)
    assert data and data[0]["url"] == "/wiki/Alan_Turing"


def test_search_page_escapes_and_finds(base):
    _, _, _, body = get(base + "/search?q=" + urllib.parse.quote("informática"))
    assert b"/wiki/Alan_Turing" in body
    _, _, _, body = get(base + "/search?q=" + urllib.parse.quote("<script>x</script>"))
    assert b"<script>x</script>" not in body


def test_search_paginates_title_and_text_results(base):
    first_title_page = get(base + "/search?q=Alan&page=1")[3]
    second_title_page = get(base + "/search?q=Alan&page=2")[3]
    assert b"/wiki/Alan_Page_00" in first_title_page
    assert b"/wiki/Alan_Page_10" in second_title_page
    assert b"P\xc3\xa1gina 2" in second_title_page and b"Anterior" in second_title_page
    assert b"page=3" in second_title_page

    first_text_page = get(base + "/search?q=documento&page=1")[3]
    second_text_page = get(base + "/search?q=documento&page=2")[3]
    assert b"Alan_Page_00" in first_text_page
    assert b"P\xc3\xa1gina 2" in second_text_page and b"Anterior" in second_text_page
    assert b"Alan_Page_00" not in second_text_page


def test_random(base):
    _, _, final_url, _ = get(base + "/random")
    assert "/wiki/" in final_url
