"""Fixtures: un ZIM sintético y un «espejo» HTTP local que imita download.kiwix.org."""
from __future__ import annotations

import hashlib
import re
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest


def build_test_zim(path: Path) -> Path:
    from libzim.writer import Creator, Hint, Item, StringProvider

    class Page(Item):
        def __init__(self, p, title, content, mime="text/html", front=True):
            super().__init__()
            self.p, self.t, self.c, self.m, self.f = p, title, content, mime, front

        def get_path(self): return self.p
        def get_title(self): return self.t
        def get_mimetype(self): return self.m
        def get_contentprovider(self): return StringProvider(self.c)
        def get_hints(self): return {Hint.FRONT_ARTICLE: self.f}

    with Creator(str(path)).config_indexing(True, "spa") as c:
        c.set_mainpath("Portada")
        c.add_item(Page("Portada", "Portada", "<html><head><title>Portada</title></head><body><a href='./Alan_Turing'>Alan Turing</a><a href='https://example.org/info'>Fuente externa</a></body></html>"))
        c.add_item(Page("Alan_Turing", "Alan Turing", "<html><head><title>Alan Turing</title></head><body>Matemático británico pionero de la informática</body></html>"))
        for number in range(25):
            page_path = f"Alan_Page_{number:02}"
            c.add_item(Page(page_path, f"Alan Page {number:02}", f"Documento de búsqueda número {number}"))
        c.add_item(Page("_mw_/estilo.css", "estilo", "body{color:#111}", "text/css", False))
        c.add_redirection("Turing", "Turing", "Alan_Turing", {Hint.FRONT_ARTICLE: True})
        for k, v in {"Title": "Wikipedia de prueba", "Language": "spa", "Description": "ZIM sintético para tests",
                     "Creator": "tests", "Publisher": "tests", "Date": "2026-01-01", "Name": "wikipedia_es_test",
                     "Source": "es.wikipedia.org"}.items():
            c.add_metadata(k, v)
    return path


@pytest.fixture(scope="session")
def test_zim(tmp_path_factory) -> Path:
    pytest.importorskip("libzim")
    return build_test_zim(tmp_path_factory.mktemp("zim") / "test.zim")


class _MirrorHandler(BaseHTTPRequestHandler):
    root: Path

    def log_message(self, *a): pass

    def do_HEAD(self): self._serve(head=True)
    def do_GET(self): self._serve(head=False)

    def _serve(self, head: bool):
        name = self.path.lstrip("/")
        if name == "":
            links = "".join(f'<a href="{p.name}">{p.name}</a>\n' for p in sorted(self.root.iterdir()))
            body = f"<html><body><pre>{links}</pre></body></html>".encode()
            return self._reply(200, body, head)
        f = self.root / name
        if not f.is_file():
            return self._reply(404, b"no", head)
        data = f.read_bytes()
        rng = self.headers.get("Range")
        if rng and (m := re.match(r"bytes=(\d+)-", rng)):
            start = int(m.group(1))
            if start >= len(data):
                return self._reply(416, b"", head)
            return self._reply(206, data[start:], head)
        return self._reply(200, data, head)

    def _reply(self, status, body, head):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head:
            self.wfile.write(body)


@pytest.fixture
def mirror(tmp_path):
    """Directorio + servidor HTTP local. Devuelve (directorio, base_url)."""
    root = tmp_path / "mirror"
    root.mkdir()
    handler = type("H", (_MirrorHandler,), {"root": root})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield root, f"http://127.0.0.1:{httpd.server_address[1]}/"
    httpd.shutdown()
    httpd.server_close()


def publish(root: Path, name: str, data: bytes, with_sha: bool = True) -> None:
    (root / name).write_bytes(data)
    if with_sha:
        (root / (name + ".sha256")).write_text(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
