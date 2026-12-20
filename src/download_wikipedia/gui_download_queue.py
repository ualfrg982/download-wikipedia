"""Cola serial de descargas para que la GUI no bloquee Tkinter."""
from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import fetch
from .download_service import DownloadProgress, download_release
from .manifest import Manifest, write_manifest
from .naming import output_name
from .sources.zim import ZimRelease


@dataclass(frozen=True)
class DownloadJob:
    job_id: str
    release: ZimRelease
    destination: Path
    expected_size: int | None
    max_size_gb: float


@dataclass(frozen=True)
class DownloadEvent:
    job_id: str
    status: str
    progress: DownloadProgress | None = None
    detail: str = ""


Runner = Callable[[DownloadJob, threading.Event, Callable[[DownloadEvent], None]], None]


class SerialDownloadQueue:
    """Procesa una tarea cada vez y publica todos los cambios mediante eventos."""

    def __init__(self, runner: Runner | None = None, on_event: Callable[[DownloadEvent], None] | None = None):
        self._runner = runner or self._run_download
        self._on_event = on_event or (lambda _event: None)
        self._condition = threading.Condition()
        self._pending: deque[DownloadJob] = deque()
        self._active: tuple[DownloadJob, threading.Event] | None = None
        self._closed = False
        self._thread = threading.Thread(target=self._work, name="wikipedia-download-queue", daemon=True)
        self._thread.start()

    def enqueue(self, job: DownloadJob) -> None:
        with self._condition:
            if self._closed:
                raise RuntimeError("La cola de descargas está cerrada.")
            if any(item.job_id == job.job_id for item in self._pending) or (
                self._active and self._active[0].job_id == job.job_id
            ):
                return
            self._pending.append(job)
            self._emit(DownloadEvent(job.job_id, "queued"))
            self._condition.notify_all()

    def cancel(self, job_id: str) -> bool:
        with self._condition:
            for job in self._pending:
                if job.job_id == job_id:
                    self._pending.remove(job)
                    self._emit(DownloadEvent(job_id, "cancelled"))
                    self._condition.notify_all()
                    return True
            if self._active and self._active[0].job_id == job_id:
                self._active[1].set()
                return True
            return False

    def close(self) -> None:
        with self._condition:
            self._closed = True
            while self._pending:
                self._emit(DownloadEvent(self._pending.popleft().job_id, "cancelled"))
            if self._active:
                self._active[1].set()
            self._condition.notify_all()

    def wait_idle(self, timeout: float | None = None) -> bool:
        with self._condition:
            return self._condition.wait_for(
                lambda: self._active is None and not self._pending, timeout=timeout
            )

    def _emit(self, event: DownloadEvent) -> None:
        try:
            self._on_event(event)
        except Exception:
            # La publicación del evento no debe terminar el hilo de la cola.
            pass

    def _work(self) -> None:
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._closed or self._pending)
                if self._closed and not self._pending:
                    return
                job = self._pending.popleft()
                cancel = threading.Event()
                self._active = (job, cancel)
            self._emit(DownloadEvent(job.job_id, "downloading"))
            try:
                self._runner(job, cancel, self._emit)
            except fetch.DownloadCancelled:
                self._emit(DownloadEvent(job.job_id, "cancelled"))
            except Exception as error:  # noqa: BLE001 - se informa en la interfaz
                self._emit(DownloadEvent(job.job_id, "error", detail=str(error)))
            else:
                self._emit(DownloadEvent(job.job_id, "downloaded"))
            finally:
                with self._condition:
                    self._active = None
                    self._condition.notify_all()

    @staticmethod
    def _run_download(job: DownloadJob, cancel: threading.Event, emit: Callable[[DownloadEvent], None]) -> None:
        folder = job.destination / output_name(job.release.lang, job.release.flavor)
        folder.mkdir(parents=True, exist_ok=True)
        try:
            result = download_release(
                job.release, folder, job.expected_size, max_size_gb=job.max_size_gb,
                on_progress=lambda progress: emit(DownloadEvent(job.job_id, "progress", progress)),
                cancel_event=cancel,
            )
        except fetch.DownloadCancelled:
            try:
                folder.rmdir()
            except OSError:
                pass  # Solo desaparece si quedó vacía.
            raise
        write_manifest(folder, Manifest(
            lang=job.release.lang, flavor=job.release.flavor, zim_file=result.path.name,
            source_url=job.release.url, release_date=job.release.date,
            size_bytes=result.size_bytes, sha256_verified=result.sha256_verified,
        ))
