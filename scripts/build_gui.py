"""Construye un ejecutable autónomo de un solo archivo para el sistema actual."""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

from PyInstaller.__main__ import run

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = PROJECT_ROOT / "build" / "pyinstaller"


def main() -> None:
    """Empaqueta Tkinter, el código y los binarios de libzim con PyInstaller."""
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    options = [
        "--clean",
        "--noconfirm",
        "--onefile",
        "--windowed",
        "--name",
        "download-wikipedia",
        "--paths",
        str(PROJECT_ROOT / "src"),
        "--hidden-import",
        "libzim",
        # La extensión Cython de libzim usa uuid dinámicamente y PyInstaller
        # no detecta esa dependencia de la biblioteca estándar.
        "--hidden-import",
        "uuid",
        "--add-data",
        f"{PROJECT_ROOT / 'logo' / 'dw-logo.png'}{os.pathsep}logo",
    ]
    if os.name == "nt":
        icon_file = _write_windows_icon()
        options.extend(["--icon", str(icon_file), "--add-data", f"{icon_file}{os.pathsep}logo"])
        options.extend(["--manifest", str(PROJECT_ROOT / "scripts" / "windows_manifest.xml")])
        options.extend(["--version-file", str(_write_windows_version_info())])
    options.extend([
        "--distpath",
        str(PROJECT_ROOT / "dist"),
        "--workpath",
        str(BUILD_DIR),
        "--specpath",
        str(BUILD_DIR),
        str(PROJECT_ROOT / "scripts" / "gui_entry.py"),
    ])
    run(options)


def _write_windows_icon() -> Path:
    """Crea un ICO multirresolución cuadrado a partir del PNG del proyecto."""
    from PIL import Image

    source = Image.open(PROJECT_ROOT / "logo" / "dw-logo.png").convert("RGBA")
    source.thumbnail((220, 220), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    canvas.alpha_composite(source, ((256 - source.width) // 2, (256 - source.height) // 2))
    icon_file = BUILD_DIR / "dw-logo.ico"
    canvas.save(icon_file, format="ICO", sizes=[(size, size) for size in (16, 24, 32, 48, 64, 128, 256)])
    return icon_file


def _write_windows_version_info() -> Path:
    """Genera los metadatos de versión del PE desde la versión de pyproject.toml."""
    project = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project["version"]
    components = tuple(int(part) for part in version.split("."))
    file_version = (components + (0, 0, 0, 0))[:4]
    fields = {
        "CompanyName": "ualfrg982",
        "FileDescription": "Download Wikipedia",
        "FileVersion": version,
        "InternalName": "download-wikipedia",
        "LegalCopyright": "Copyright 2026 ualfrg982",
        "OriginalFilename": "download-wikipedia.exe",
        "ProductName": "Download Wikipedia",
        "ProductVersion": version,
        "Comments": "Source: https://github.com/ualfrg982/download-wikipedia",
    }
    string_fields = ",\n".join(
        f"            StringStruct({key!r}, {value!r})" for key, value in fields.items()
    )
    version_info = f"""VSVersionInfo(
    ffi=FixedFileInfo(filevers={file_version!r}, prodvers={file_version!r},
        mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable('040904B0', [
{string_fields}
        ])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])
    ]
)
"""
    version_file = BUILD_DIR / "windows_version_info.txt"
    version_file.write_text(version_info, encoding="utf-8")
    return version_file


if __name__ == "__main__":
    main()
