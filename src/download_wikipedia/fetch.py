"""Parte 1: descarga HTTP básica (solo librería estándar).

- http_get: descarga pequeña en memoria con reintentos.
- remote_size: tamaño remoto por HEAD.
- download_file: descarga grande con reanudación (.part) y verificación SHA-256.
- url_to_filename: nombre de archivo seguro a partir de una URL (subcomando `get`).
"""
from __future__ import annotations

import hashlib
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

from . import USER_AGENT

_FORBIDDEN = '/\\:*?"<>|'


class DownloadCancelled(Exception):
    """La descarga se detuvo mediante el evento de cancelación."""


def _request(url: str, method: str = "GET", extra: dict[str, str] | None = None) -> urllib.request.Request:
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
    headers.update(extra or {})
    return urllib.request.Request(url, headers=headers, method=method)


def _retry_after(err: urllib.error.HTTPError, attempt: int) -> int:
    try:
        return max(1, int(err.headers.get("Retry-After", "")))
    except ValueError:
        return 2**attempt


def http_get(url: str, retries: int = 4, timeout: int = 20) -> bytes:
    """Descarga `url` en memoria. Reintenta ante 429/503 y errores de red."""
    last: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(_request(url), timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                last = e
                time.sleep(_retry_after(e, attempt))
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(2**attempt)
    raise RuntimeError(f"No se pudo descargar {url}: {last}")


def remote_size(url: str, timeout: int = 20) -> int | None:
    """Tamaño en bytes según la cabecera Content-Length (HEAD), o None si no se sabe."""
    try:
        with urllib.request.urlopen(_request(url, "HEAD"), timeout=timeout) as resp:
            value = resp.headers.get("Content-Length")
            return int(value) if value else None
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def sha256_of(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def fetch_sha256(url: str) -> str | None:
    """Lee `<url>.sha256` (formato «hash  nombre»). None si no existe."""
    try:
        text = http_get(url + ".sha256").decode("utf-8", "replace")
    except (urllib.error.HTTPError, RuntimeError):
        return None
    token = text.split()[0].lower() if text.split() else ""
    return token if len(token) == 64 and all(c in "0123456789abcdef" for c in token) else None


def _human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024
    return f"{n:.1f} TB"


def download_file(
    url: str,
    dest: Path,
    *,
    expected_size: int | None = None,
    expected_sha256: str | None = None,
    retries: int = 6,
    timeout: int = 30,
    progress: bool = True,
    on_progress: Callable[[int, int | None], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> Path:
    """Descarga `url` a `dest` con reanudación. Escribe en `dest.part` y renombra al terminar."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")

    if dest.exists() and (expected_size is None or dest.stat().st_size == expected_size):
        return dest

    last: Exception | None = None
    for attempt in range(retries):
        if cancel_event is not None and cancel_event.is_set():
            raise DownloadCancelled("Descarga cancelada.")
        offset = part.stat().st_size if part.exists() else 0
        if expected_size is not None and offset == expected_size:
            break  # ya estaba completo
        extra = {"Range": f"bytes={offset}-"} if offset else None
        try:
            with urllib.request.urlopen(_request(url, extra=extra), timeout=timeout) as resp:
                if offset and resp.status != 206:
                    offset = 0  # el servidor ignoró Range: empezar de cero
                total = (int(resp.headers.get("Content-Length", 0)) + offset) or expected_size
                mode = "ab" if offset else "wb"
                done = offset
                t0 = time.monotonic()
                if on_progress is not None:
                    on_progress(done, total)
                with open(part, mode) as out:
                    while True:
                        if cancel_event is not None and cancel_event.is_set():
                            raise DownloadCancelled("Descarga cancelada.")
                        block = resp.read(1 << 20)
                        if not block:
                            break
                        out.write(block)
                        done += len(block)
                        if progress:
                            _print_progress(done, total, offset, t0)
                        if on_progress is not None:
                            on_progress(done, total)
                if progress:
                    print(file=sys.stderr)
            break
        except urllib.error.HTTPError as e:
            if e.code == 416:  # rango no satisfacible: probablemente ya completo
                break
            if e.code in (429, 503):
                last = e
                time.sleep(_retry_after(e, attempt))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
            time.sleep(min(60, 2**attempt))
    else:
        raise RuntimeError(f"Descarga incompleta tras {retries} intentos: {last}")

    size = part.stat().st_size
    if expected_size is not None and size != expected_size:
        raise RuntimeError(f"Tamaño inesperado: {size} bytes (esperados {expected_size}). Vuelve a ejecutar para reanudar.")
    if expected_sha256 is not None:
        if progress:
            print("Verificando SHA-256...", file=sys.stderr)
        if sha256_of(part) != expected_sha256:
            part.unlink()
            raise RuntimeError("La suma SHA-256 no coincide; se ha borrado el archivo parcial. Reintenta.")
    part.replace(dest)
    return dest


def _print_progress(done: int, total: int | None, start_offset: int, t0: float) -> None:
    elapsed = max(time.monotonic() - t0, 1e-6)
    speed = (done - start_offset) / elapsed
    if total:
        pct = 100 * done / total
        eta = (total - done) / speed if speed > 0 else 0
        msg = f"\r{pct:5.1f}%  {_human(done)} / {_human(total)}  {_human(speed)}/s  ETA {int(eta // 60)} min"
    else:
        msg = f"\r{_human(done)}  {_human(speed)}/s"
    print(msg, end="", file=sys.stderr, flush=True)


def url_to_filename(url: str) -> str:
    """URL -> nombre de archivo seguro («.../wiki/Alan_Turing» -> «Alan_Turing.html»)."""
    path = urllib.parse.urlparse(url).path
    title = urllib.parse.unquote(path.rsplit("/", 1)[-1]) or "index"
    safe = "".join("_" if c in _FORBIDDEN else c for c in title)
    return safe[:200] + ".html"


def get_page(url: str, out_dir: Path) -> Path:
    """Parte 1: descarga una página a `out_dir` y devuelve la ruta del archivo."""
    out_dir = Path(out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / url_to_filename(url)
    dest.write_bytes(http_get(url))
    return dest
