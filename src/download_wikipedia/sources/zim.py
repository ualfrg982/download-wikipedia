"""Backend ZIM: descarga el archivo .zim de una Wikipedia desde download.kiwix.org.

No hace falta tener Kiwix instalado: el .zim es solo un archivo. Lo lee `libzim`
(ver server.py). Variantes permitidas: `nopic` (artículos completos sin imágenes) y
`mini` (solo introducción + infobox). `maxi` (con imágenes) queda excluida por decisión
del proyecto.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .. import fetch
from ..naming import zim_lang_code

BASE_URL = "https://download.kiwix.org/zim/wikipedia/"
FLAVORS = ("nopic", "mini")
DEFAULT_FLAVOR = "nopic"


@dataclass(frozen=True)
class ZimRelease:
    filename: str
    url: str
    date: str  # AAAA-MM
    flavor: str


def parse_listing(html: str, lang: str, flavor: str, base_url: str = BASE_URL) -> list[ZimRelease]:
    """Extrae del listado de directorio los .zim de ese idioma y variante."""
    if flavor not in FLAVORS:
        raise ValueError(f"Variante no permitida: {flavor!r}. Usa una de {FLAVORS}.")
    code = re.escape(zim_lang_code(lang))
    pattern = re.compile(rf'href="(wikipedia_{code}_all_{flavor}_(\d{{4}}-\d{{2}})\.zim)"')
    found = {m.group(1): m.group(2) for m in pattern.finditer(html)}
    return [ZimRelease(name, base_url + name, date, flavor) for name, date in sorted(found.items())]


def latest(releases: list[ZimRelease]) -> ZimRelease | None:
    return max(releases, key=lambda r: r.date) if releases else None


def find_release(lang: str, flavor: str = DEFAULT_FLAVOR, base_url: str = BASE_URL) -> ZimRelease:
    html = fetch.http_get(base_url).decode("utf-8", "replace")
    release = latest(parse_listing(html, lang, flavor, base_url))
    if release is None:
        raise LookupError(
            f"No hay ZIM «{flavor}» para el idioma {lang!r} en {base_url}. "
            "Comprueba el código de idioma o prueba otra variante."
        )
    return release


def download_release(release: ZimRelease, folder: Path, expected_size: int | None, *, progress: bool = True) -> tuple[Path, bool]:
    """Descarga y verifica. Devuelve (ruta, sha256_verificado)."""
    sha = fetch.fetch_sha256(release.url)
    path = fetch.download_file(
        release.url,
        Path(folder) / release.filename,
        expected_size=expected_size,
        expected_sha256=sha,
        progress=progress,
    )
    return path, sha is not None
