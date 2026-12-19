"""Servicio de descarga de ZIM compartido por la CLI y la interfaz gráfica."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import fetch
from .sources.zim import ZimRelease


@dataclass(frozen=True)
class DownloadProgress:
    """Instantánea del avance de una descarga."""

    downloaded_bytes: int
    total_bytes: int | None
    bytes_per_second: float

    @property
    def fraction(self) -> float | None:
        if not self.total_bytes:
            return None
        return min(1.0, self.downloaded_bytes / self.total_bytes)


@dataclass(frozen=True)
class DownloadResult:
    """Resultado verificado de una edición descargada."""

    path: Path
    size_bytes: int
    sha256_verified: bool


def download_release(
    release: ZimRelease,
    folder: Path,
    expected_size: int | None = None,
    *,
    max_size_gb: float | None = 100,
    on_progress: Callable[[DownloadProgress], None] | None = None,
    cancel_event: threading.Event | None = None,
    keep_partial: bool = False,
    terminal_progress: bool = False,
) -> DownloadResult:
    """Descarga una edición; por defecto, una cancelación o error limpia el `.part`."""
    destination = Path(folder) / release.filename
    part = destination.with_name(destination.name + ".part")
    started = time.monotonic()

    def report(done: int, total: int | None) -> None:
        if on_progress is not None:
            elapsed = max(time.monotonic() - started, 1e-6)
            on_progress(DownloadProgress(done, total, done / elapsed))

    try:
        if cancel_event is not None and cancel_event.is_set():
            raise fetch.DownloadCancelled("Descarga cancelada.")
        if expected_size is None:
            expected_size = fetch.remote_size(release.url)
        if (
            max_size_gb is not None
            and expected_size is not None
            and expected_size > max_size_gb * 1024**3
        ):
            raise RuntimeError(
                f"El archivo supera el límite configurado de {max_size_gb:g} GB."
            )
        sha256 = fetch.fetch_sha256(release.url)
        path = fetch.download_file(
            release.url,
            destination,
            expected_size=expected_size,
            expected_sha256=sha256,
            progress=terminal_progress,
            on_progress=report,
            cancel_event=cancel_event,
        )
        return DownloadResult(path, path.stat().st_size, sha256 is not None)
    except BaseException:
        if not keep_partial:
            part.unlink(missing_ok=True)
        raise
