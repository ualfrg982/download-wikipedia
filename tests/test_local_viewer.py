import threading
import urllib.request

import pytest

from download_wikipedia.local_viewer import LocalViewerManager


class FakeServer:
    def __init__(self):
        self.server_address = ("127.0.0.1", 49152)
        self.stopped = threading.Event()
        self.closed = False
        self.content_released = False

    def serve_forever(self):
        self.stopped.wait()

    def shutdown(self):
        self.stopped.set()

    def server_close(self):
        self.closed = True

    def release_content(self):
        self.content_released = True


def test_viewer_manager_starts_reuses_and_closes_server(tmp_path):
    zim = tmp_path / "wikipedia_es_all_mini_2026-10.zim"
    zim.write_bytes(b"not parsed by this service test")
    servers = []
    opened = []

    def factory(path, host, port):
        assert path == zim
        assert host == "127.0.0.1" and port == 0
        server = FakeServer()
        servers.append(server)
        return server

    manager = LocalViewerManager(
        server_factory=factory,
        browser_opener=lambda url: opened.append(url) or True,
        readiness_check=lambda port: port == 49152,
    )

    first = manager.open(zim)
    second = manager.open(zim)

    assert first == second == "http://127.0.0.1:49152/"
    assert len(servers) == 1
    assert opened == [first, second]
    manager.close()
    assert servers[0].closed
    with pytest.raises(RuntimeError, match="ya se cerró"):
        manager.open(zim)


def test_viewer_manager_reports_missing_zim(tmp_path):
    manager = LocalViewerManager(readiness_check=lambda _: True)

    with pytest.raises(FileNotFoundError, match="ZIM válido"):
        manager.open(tmp_path / "missing.zim")


def test_viewer_manager_closes_one_zim_before_deletion_and_can_reopen(tmp_path):
    zim = tmp_path / "wikipedia_es_all_mini_2026-10.zim"
    zim.write_bytes(b"not parsed by this service test")
    servers = []

    def factory(path, host, port):
        server = FakeServer()
        servers.append(server)
        return server

    manager = LocalViewerManager(
        server_factory=factory,
        browser_opener=lambda _: True,
        readiness_check=lambda _: True,
    )
    manager.open(zim)
    manager.close_path(zim)

    assert servers[0].closed
    assert servers[0].content_released
    manager.open(zim)
    assert len(servers) == 2
    manager.close()


def test_viewer_manager_opens_real_local_server(test_zim):
    opened = []
    manager = LocalViewerManager(browser_opener=lambda url: opened.append(url) or True)
    try:
        url = manager.open(test_zim)
        with urllib.request.urlopen(url, timeout=3) as response:
            body = response.read()
        assert response.status == 200
        assert b"Wikipedia de prueba" in body
        assert opened == [url]
    finally:
        manager.close()
