"""Configuración persistente de la aplicación de escritorio."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_UI_LANGUAGES = ("en", "es")


@dataclass(frozen=True)
class AppConfig:
    ui_language: str = "en"
    download_dir: str = ""


def default_download_dir() -> Path:
    return Path.home() / "Downloads" / "download-wikipedia"


def config_file() -> Path:
    """Ruta de configuración por usuario en Windows o Linux."""
    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / "download-wikipedia" / "settings.json"


def load_config(path: Path | str | None = None) -> AppConfig:
    """Carga preferencias; una configuración dañada vuelve a los valores predeterminados."""
    config_path = Path(path) if path is not None else config_file()
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    language = payload.get("ui_language", "en")
    if language not in SUPPORTED_UI_LANGUAGES:
        language = "en"
    directory = payload.get("download_dir", "")
    if not isinstance(directory, str):
        directory = ""
    return AppConfig(language, directory or str(default_download_dir()))


def save_config(config: AppConfig, path: Path | str | None = None) -> Path:
    """Guarda preferencias sustituyendo el JSON de forma atómica."""
    if config.ui_language not in SUPPORTED_UI_LANGUAGES:
        raise ValueError(f"Idioma de interfaz no admitido: {config.ui_language!r}")
    config_path = Path(path) if path is not None else config_file()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(
        {"ui_language": config.ui_language, "download_dir": config.download_dir},
        ensure_ascii=False,
        indent=2,
    ) + "\n"
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=config_path.parent,
            prefix=config_path.name + ".", suffix=".tmp", delete=False,
        ) as stream:
            temporary = stream.name
            stream.write(data)
        Path(temporary).replace(config_path)
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)
    return config_path
