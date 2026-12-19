"""Descubre ediciones completas y transferencias parciales en la carpeta local."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .manifest import read_manifest
from .naming import normalize_lang, output_name
from .sources.zim import FLAVORS

_PARTIAL_NAME = re.compile(
    r"^wikipedia_(?P<zim_lang>[a-z0-9_-]+)_all_(?P<flavor>nopic|mini)_"
    r"(?P<date>\d{4}-\d{2})\.zim\.part$"
)


@dataclass(frozen=True)
class LocalDownload:
    """Una edición local completa o una descarga parcial encontrada en disco."""

    lang: str
    flavor: str
    folder: Path
    zim_path: Path | None
    size_bytes: int
    total_bytes: int | None
    release_date: str
    downloaded_at: str
    status: str


def discover_downloads(root: Path | str) -> list[LocalDownload]:
    """Escanea solo carpetas `WIKIPEDIA_*` de primer nivel, sin seguir enlaces simbólicos.

    Una edición completa requiere un manifiesto válido y el ZIM apuntado por él. Los `.part` se
    detectan aparte para poder mostrarlos como incompletos; la GUI no los reanuda en 0.2.
    """
    if not str(root).strip():
        return []
    directory = Path(root).expanduser()
    if not directory.is_dir():
        return []
    entries: list[LocalDownload] = []
    if directory.is_symlink():
        return []
    if directory.name.upper().startswith("WIKIPEDIA_"):
        folders = [directory]
    else:
        try:
            folders = sorted(
                (path for path in directory.iterdir()
                 if path.is_dir() and not path.is_symlink() and path.name.upper().startswith("WIKIPEDIA_")),
                key=lambda path: path.name.casefold(),
            )
        except OSError:
            return []
    for folder in folders:
        complete = _complete_download(folder)
        if complete is not None:
            entries.append(complete)
            continue
        entries.extend(_partial_downloads(folder))
    return sorted(entries, key=lambda item: (item.lang.casefold(), item.flavor, item.status))


def _complete_download(folder: Path) -> LocalDownload | None:
    try:
        manifest = read_manifest(folder)
    except (OSError, ValueError):
        return None
    if not isinstance(manifest, dict):
        return None
    lang = manifest.get("lang")
    flavor = manifest.get("flavor")
    filename = manifest.get("zim_file")
    release_date = manifest.get("release_date")
    downloaded_at = manifest.get("downloaded_at", "")
    size = manifest.get("size_bytes")
    if not all(isinstance(value, str) and value for value in (lang, flavor, filename, release_date)):
        return None
    try:
        lang = normalize_lang(lang)
    except ValueError:
        return None
    if (
        flavor not in FLAVORS
        or Path(filename).name != filename
        or "/" in filename
        or "\\" in filename
        or not filename.endswith(".zim")
    ):
        return None
    if folder.name.upper() != output_name(lang):
        return None
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        return None
    if not isinstance(downloaded_at, str):
        downloaded_at = ""
    zim_path = folder / filename
    if zim_path.is_symlink() or not zim_path.is_file():
        return None
    try:
        actual_size = zim_path.stat().st_size
    except OSError:
        return None
    if actual_size != size:
        return None
    return LocalDownload(lang, flavor, folder, zim_path, actual_size, actual_size,
                         release_date, downloaded_at, "downloaded")


def _partial_downloads(folder: Path) -> list[LocalDownload]:
    entries: list[LocalDownload] = []
    for part in sorted(folder.glob("*.zim.part"), key=lambda path: path.name.casefold()):
        if part.is_symlink():
            continue
        match = _PARTIAL_NAME.fullmatch(part.name)
        if match is None:
            continue
        zim_lang = match.group("zim_lang")
        lang = "simple" if zim_lang == "en-simple" else zim_lang.replace("_", "-")
        try:
            lang = normalize_lang(lang)
        except ValueError:
            continue
        if folder.name.upper() != output_name(lang):
            continue
        try:
            size = part.stat().st_size
        except OSError:
            continue
        entries.append(LocalDownload(
            lang=lang,
            flavor=match.group("flavor"),
            folder=folder,
            zim_path=None,
            size_bytes=size,
            total_bytes=None,
            release_date=match.group("date"),
            downloaded_at="",
            status="partial",
        ))
    return entries
