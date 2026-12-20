"""Arranque y ciclo de vida de servidores locales para la GUI."""
from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from typing import Callable

from .server import _open_browser, create_server


class LocalViewerManager:
    """Abre ZIM locales en servidores efímeros y los reutiliza mientras viva la app."""

    def __init__(
        self,
        server_factory: Callable = create_server,
        browser_opener: Callable[[str], bool] = _open_browser,
        readiness_check: Callable[[int], bool] | None = None,
    ):
        self.server_factory = server_factory
        self.browser_opener = browser_opener
        self.readiness_check = readiness_check or _wait_for_port
        self._servers: dict[Path, tuple[object, threading.Thread]] = {}
        self._lock = threading.Lock()
        self._closed = False

    def open(self, zim_path: Path | str) -> str:
        """Arranca o reutiliza el visor de `zim_path` y abre una pestaña del navegador."""
        path = Path(zim_path).expanduser().resolve()
        if not path.is_file() or path.suffix.lower() != ".zim":
            raise FileNotFoundError(f"No encuentro un archivo ZIM válido en {path}.")
        with self._lock:
            if self._closed:
                raise RuntimeError("El visor local ya se cerró con la aplicación.")
            managed = self._servers.get(path)
            if managed is None:
                server = self.server_factory(path, "127.0.0.1", 0)
                thread = threading.Thread(
                    target=server.serve_forever,
                    name=f"wikipedia-viewer-{path.stem}",
                    daemon=True,
                )
                thread.start()
                self._servers[path] = (server, thread)
            else:
                server, thread = managed
        address = server.server_address
        port = int(address[1])
        url = f"http://127.0.0.1:{port}/"
        if not thread.is_alive() or not self.readiness_check(port):
            raise RuntimeError(f"El visor local no respondió en {url}")
        if not self.browser_opener(url):
            raise RuntimeError(f"No se pudo abrir el navegador. Puedes abrir manualmente {url}")
        return url

    def close(self) -> None:
        """Detiene los servidores que inició esta instancia de la aplicación."""
        with self._lock:
            self._closed = True
            managed = list(self._servers.values())
            self._servers.clear()
        for server, thread in managed:
            self._stop_server(server, thread)

    def close_path(self, zim_path: Path | str) -> None:
        """Detiene el visor de un ZIM para liberar el archivo antes de borrarlo."""
        path = Path(zim_path).expanduser().resolve()
        with self._lock:
            managed = self._servers.pop(path, None)
            if managed is not None:
                self._stop_server(*managed)

    @staticmethod
    def _stop_server(server: object, thread: threading.Thread) -> None:
        if thread.is_alive():
            server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        release_content = getattr(server, "release_content", None)
        if release_content is not None:
            release_content()


def _wait_for_port(port: int, timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                return True
        except OSError:
            time.sleep(0.05)
    return False
