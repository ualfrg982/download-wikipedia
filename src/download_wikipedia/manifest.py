"""manifest.json: describe qué hay dentro de una carpeta WIKIPEDIA_XX."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import __version__

MANIFEST_NAME = "manifest.json"


@dataclass
class Manifest:
    lang: str
    flavor: str
    zim_file: str
    source_url: str
    release_date: str
    size_bytes: int
    sha256_verified: bool
    downloaded_at: str = ""
    tool_version: str = __version__

    def __post_init__(self) -> None:
        if not self.downloaded_at:
            self.downloaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_manifest(folder: Path, manifest: Manifest) -> Path:
    path = Path(folder) / MANIFEST_NAME
    path.write_text(json.dumps(asdict(manifest), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def read_manifest(folder: Path) -> dict | None:
    path = Path(folder) / MANIFEST_NAME
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
