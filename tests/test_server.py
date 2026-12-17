import json
import threading
import urllib.error
import urllib.parse
import urllib.request

import pytest

pytest.importorskip("libzim")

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


def test_home(base):
    _, _, _, body = get(base + "/home")
    assert b"Wikipedia de prueba" in body and b"/wiki/Portada" in body


def test_article_and_utf8(base):
    status, ctype, _, body = get(base + "/wiki/Alan_Turing")
    assert status == 200 and ctype.startswith("text/html") and "informática".encode() in body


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


def test_random(base):
    _, _, final_url, _ = get(base + "/random")
    assert "/wiki/" in final_url
