"""Descubre ediciones completas y transferencias parciales en la carpeta local."""
from __future__ import annotations

import re
import os
from dataclasses import dataclass
from pathlib import Path

from .manifest import read_manifest
from .naming import normalize_lang, output_name
from .sources.zim import FLAVORS

_PARTIAL_NAME = re.compile(
    r"^wikipedia_(?P<zim_lang>[a-z0-9_-]+)_all_(?P<flavor>nopic|mini)_"
    r"(?P<date>\d{4}-\d{2})\.zim\.part$"
)
_ZIM_NAME = re.compile(
    r"^wikipedia_(?P<zim_lang>[a-z0-9_-]+)_all_(?P<flavor>nopic|mini)_"
    r"(?P<date>\d{4}-\d{2})\.zim$"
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
    partial_path: Path | None = None


@dataclass(frozen=True)
class DeletionResult:
    """Archivos eliminados y si se pudo retirar la carpeta vacía de la edición."""

    deleted_files: tuple[Path, ...]
    folder_removed: bool


def discover_downloads(root: Path | str) -> list[LocalDownload]:
    """Busca carpetas `WIKIPEDIA_*` hasta dos niveles bajo la ubicación elegida.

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
        folders = _wikipedia_folders(directory, max_depth=3)
    for folder in folders:
        complete = _complete_download(folder)
        if complete is not None:
            entries.append(complete)
            continue
        entries.extend(_partial_downloads(folder))
    manifested_zims = {entry.zim_path for entry in entries if entry.zim_path is not None}
    entries.extend(_standalone_downloads(directory, manifested_zims))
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
    if folder.name.upper() not in {output_name(lang, flavor).upper(), output_name(lang).upper()}:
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
        if folder.name.upper() not in {
            output_name(lang, match.group("flavor")).upper(), output_name(lang).upper(),
        }:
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
            partial_path=part,
        ))
    return entries


def _standalone_downloads(folder: Path, excluded: set[Path]) -> list[LocalDownload]:
    """Descubre ZIM reconocibles que no pertenecen a un manifiesto de edición."""
    entries: list[LocalDownload] = []
    if (folder / "manifest.json").exists():
        return entries
    try:
        files = sorted(folder.glob("*.zim"), key=lambda path: path.name.casefold())
    except OSError:
        return entries
    for path in files:
        if path in excluded or path.is_symlink() or not path.is_file():
            continue
        match = _ZIM_NAME.fullmatch(path.name)
        if match is None:
            continue
        zim_lang = match.group("zim_lang")
        lang = "simple" if zim_lang == "en-simple" else zim_lang.replace("_", "-")
        try:
            lang = normalize_lang(lang)
            size = path.stat().st_size
        except (ValueError, OSError):
            continue
        entries.append(LocalDownload(
            lang, match.group("flavor"), folder, path, size, size,
            match.group("date"), "", "standalone",
        ))
    return entries


def delete_download(entry: LocalDownload, selected_root: Path | str) -> DeletionResult:
    """Borra solo los archivos verificados de una edición bajo la ubicación seleccionada.

    La carpeta de la ubicación seleccionada nunca se elimina. Una carpeta de edición se retira
    únicamente si queda vacía después de borrar sus propios archivos.
    """
    root = Path(selected_root).expanduser()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("La ubicación seleccionada ya no es una carpeta válida.")
    root_path = Path(os.path.abspath(root))
    folder = Path(os.path.abspath(entry.folder))
    try:
        folder.relative_to(root_path)
    except ValueError as error:
        raise ValueError("La descarga está fuera de la ubicación seleccionada.") from error
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("La carpeta de la descarga ya no es válida o es un enlace simbólico.")
    cursor = folder
    while cursor != root_path:
        if cursor.is_symlink():
            raise ValueError("La ruta de la descarga contiene un enlace simbólico.")
        cursor = cursor.parent
    if root_path.is_symlink():
        raise ValueError("La ubicación seleccionada no puede ser un enlace simbólico.")

    if entry.status == "downloaded":
        current = _complete_download(folder)
        if (
            current is None or current.lang != entry.lang or current.flavor != entry.flavor
            or current.zim_path != entry.zim_path
        ):
            raise ValueError("La descarga cambió desde que se mostró; actualiza la lista antes de borrarla.")
        manifest_path = folder / "manifest.json"
        if manifest_path.is_symlink():
            raise ValueError("No se borra un manifiesto que sea un enlace simbólico.")
        files = (current.zim_path, manifest_path)
    elif entry.status == "partial":
        part = entry.partial_path
        matches = _partial_downloads(folder)
        if (
            part is None or part.is_symlink() or not part.is_file()
            or not any(item.partial_path == part and item.lang == entry.lang
                       and item.flavor == entry.flavor for item in matches)
        ):
            raise ValueError("El parcial cambió desde que se mostró; actualiza la lista antes de borrarlo.")
        files = (part,)
    elif entry.status == "standalone":
        path = entry.zim_path
        if (
            path is None or path.parent != folder or path.is_symlink()
            or not path.is_file()
            or not any(item.zim_path == path and item.lang == entry.lang
                       and item.flavor == entry.flavor for item in _standalone_downloads(folder, set()))
        ):
            raise ValueError("El ZIM suelto cambió desde que se mostró; actualiza la lista antes de borrarlo.")
        files = (path,)
    else:
        raise ValueError("El tipo de descarga seleccionado no se puede borrar.")

    for path in files:
        path.unlink()
    folder_removed = False
    if folder != root_path and entry.status != "standalone":
        try:
            folder.rmdir()
            folder_removed = True
        except OSError:
            pass  # Si quedan archivos, se conserva la carpeta.
    return DeletionResult(tuple(files), folder_removed)


def _wikipedia_folders(root: Path, max_depth: int) -> list[Path]:
    """Encuentra carpetas de edición sin atravesar enlaces simbólicos."""
    found: list[Path] = []
    pending = [(root, 0)]
    while pending:
        parent, depth = pending.pop()
        if depth >= max_depth:
            continue
        try:
            children = sorted(parent.iterdir(), key=lambda path: path.name.casefold(), reverse=True)
        except OSError:
            continue
        for child in children:
            if not child.is_dir() or child.is_symlink():
                continue
            if child.name.upper().startswith("WIKIPEDIA_"):
                found.append(child)
            else:
                pending.append((child, depth + 1))
    return sorted(found, key=lambda path: str(path).casefold())
