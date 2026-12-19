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
from html.parser import HTMLParser

from .. import fetch
from ..naming import normalize_lang, zim_lang_code

BASE_URL = "https://download.kiwix.org/zim/wikipedia/"
FLAVORS = ("nopic", "mini")
DEFAULT_FLAVOR = "nopic"


@dataclass(frozen=True)
class ZimRelease:
    filename: str
    url: str
    date: str  # AAAA-MM
    flavor: str
    lang: str = ""
    size_label: str | None = None


_CATALOG_FILENAME = re.compile(
    r"^wikipedia_(?P<zim_lang>[a-z0-9_-]+)_all_(?P<flavor>nopic|mini)_"
    r"(?P<date>\d{4}-\d{2})\.zim$"
)
_SIZE_LABEL = re.compile(r"^\s*\d+(?:\.\d+)?\s*[KMGTPE]?i?B?\s*$", re.IGNORECASE)


class _DirectoryIndexParser(HTMLParser):
    """Extrae enlaces y celdas de cada fila del índice HTML de Kiwix."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[tuple[str, list[str]]] = []
        self._in_row = False
        self._cells: list[str] = []
        self._cell_parts: list[str] | None = None
        self._href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._in_row = True
            self._cells = []
            self._href = None
        elif tag == "td" and self._in_row:
            self._cell_parts = []
        elif tag == "a" and self._in_row:
            self._href = dict(attrs).get("href")

    def handle_data(self, data: str) -> None:
        if self._cell_parts is not None:
            self._cell_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "td" and self._cell_parts is not None:
            self._cells.append("".join(self._cell_parts).strip())
            self._cell_parts = None
        elif tag == "tr" and self._in_row:
            if self._href:
                self.rows.append((self._href, self._cells))
            self._in_row = False
            self._cells = []
            self._href = None


def parse_listing(html: str, lang: str, flavor: str, base_url: str = BASE_URL) -> list[ZimRelease]:
    """Extrae del listado de directorio los .zim de ese idioma y variante."""
    if flavor not in FLAVORS:
        raise ValueError(f"Variante no permitida: {flavor!r}. Usa una de {FLAVORS}.")
    code = re.escape(zim_lang_code(lang))
    pattern = re.compile(rf'href="(wikipedia_{code}_all_{flavor}_(\d{{4}}-\d{{2}})\.zim)"')
    found = {m.group(1): m.group(2) for m in pattern.finditer(html)}
    return [ZimRelease(name, base_url + name, date, flavor, normalize_lang(lang))
            for name, date in sorted(found.items())]


def parse_catalog_listing(
    html: str,
    flavor: str = DEFAULT_FLAVOR,
    base_url: str = BASE_URL,
) -> list[ZimRelease]:
    """Extrae la última edición completa por idioma desde el índice global de Kiwix.

    Usa el tamaño publicado por el índice como etiqueta de presentación; para validar el límite y
    el espacio antes de descargar se debe consultar el tamaño exacto con `fetch.remote_size`.
    """
    if flavor not in FLAVORS:
        raise ValueError(f"Variante no permitida: {flavor!r}. Usa una de {FLAVORS}.")
    parser = _DirectoryIndexParser()
    parser.feed(html)
    rows = list(parser.rows)
    # El índice Apache de Kiwix usa enlaces en un bloque <pre>, sin filas <tr>/<td>.
    for anchor in re.finditer(r'<a\s+href="([^"]+)"[^>]*>.*?</a>([^\r\n]*)', html, re.IGNORECASE):
        href, tail = anchor.groups()
        plain_tail = re.sub(r"<[^>]*>", " ", tail)
        tokens = plain_tail.split()
        size_label = next((token for token in reversed(tokens) if _SIZE_LABEL.fullmatch(token)), None)
        if size_label:
            rows.append((href, [size_label]))
    latest_by_lang: dict[str, ZimRelease] = {}
    for href, cells in rows:
        match = _CATALOG_FILENAME.fullmatch(href)
        if not match or match.group("flavor") != flavor:
            continue
        zim_lang = match.group("zim_lang")
        lang = "simple" if zim_lang == "en-simple" else zim_lang.replace("_", "-")
        size_label = next((cell for cell in cells if _SIZE_LABEL.fullmatch(cell)), None)
        filename = href
        release = ZimRelease(
            filename=filename,
            url=base_url.rstrip("/") + "/" + filename,
            date=match.group("date"),
            flavor=flavor,
            lang=lang,
            size_label=size_label,
        )
        previous = latest_by_lang.get(lang)
        if previous is None or release.date > previous.date:
            latest_by_lang[lang] = release
    return [latest_by_lang[lang] for lang in sorted(latest_by_lang)]


def available_releases(
    flavor: str = DEFAULT_FLAVOR,
    *,
    refresh: bool = False,
    cache_dir: Path | str | None = None,
) -> list[ZimRelease]:
    """Devuelve el catálogo global mediante la caché compartida con la interfaz gráfica."""
    from .catalog import get_catalog

    return list(get_catalog(flavor, refresh=refresh, cache_dir=cache_dir).releases)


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


def download_release(
    release: ZimRelease,
    folder: Path,
    expected_size: int | None,
    *,
    progress: bool = True,
) -> tuple[Path, bool]:
    """Compatibilidad de la CLI: usa el servicio común y conserva sus parciales."""
    from ..download_service import download_release as run_download

    result = run_download(
        release, folder, expected_size, max_size_gb=None, keep_partial=True,
        terminal_progress=progress,
    )
    return result.path, result.sha256_verified
