"""Catálogo global de ediciones ZIM y nombres localizados de idiomas."""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .. import fetch
from ..naming import normalize_lang
from . import zim

CATALOG_CACHE_VERSION = 1
DEFAULT_CACHE_AGE = timedelta(hours=24)
LANGUAGE_INFO_URL = "https://en.wikipedia.org/w/api.php"
_LANGUAGE_CODE = re.compile(r"^[a-z][a-z0-9_-]{1,30}$")
_CACHE_FILENAME = re.compile(
    r"^wikipedia_(?P<zim_lang>[a-z0-9_-]+)_all_(?P<flavor>nopic|mini)_"
    r"(?P<date>\d{4}-\d{2})\.zim$"
)


class CatalogUnavailableError(RuntimeError):
    """No se puede cargar el catálogo ni hay una copia válida en caché."""


@dataclass(frozen=True)
class CatalogSnapshot:
    flavor: str
    releases: tuple[zim.ZimRelease, ...]
    fetched_at: datetime
    stale: bool = False
    warning: str = ""


@dataclass(frozen=True)
class LanguageNames:
    locale: str
    names: dict[str, str]
    fetched_at: datetime
    stale: bool = False
    warning: str = ""

    def __getitem__(self, code: str) -> str:
        return self.names[code]

    def get(self, code: str, default: str | None = None) -> str | None:
        return self.names.get(code, default)


def default_cache_dir() -> Path:
    """Devuelve la carpeta de caché del usuario para Windows o Linux."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        root = Path(base) if base else Path.home() / "AppData" / "Local"
    else:
        base = os.environ.get("XDG_CACHE_HOME")
        root = Path(base) if base and Path(base).is_absolute() else Path.home() / ".cache"
    return root / "download-wikipedia"


def get_catalog(
    flavor: str = zim.DEFAULT_FLAVOR,
    *,
    refresh: bool = False,
    cache_dir: Path | str | None = None,
    max_age: timedelta = DEFAULT_CACHE_AGE,
) -> CatalogSnapshot:
    """Carga el catálogo, usa una copia reciente o sirve la última caché si falla la red."""
    if flavor not in zim.FLAVORS:
        raise ValueError(f"Variante no permitida: {flavor!r}. Usa una de {zim.FLAVORS}.")
    if max_age < timedelta(0):
        raise ValueError("max_age no puede ser negativo.")
    root = Path(cache_dir) if cache_dir is not None else default_cache_dir()
    path = root / f"catalog-{flavor}.json"
    cached = _load_catalog_cache(path, flavor)
    now = datetime.now(timezone.utc)
    if cached and not refresh and now - cached.fetched_at <= max_age:
        return cached

    try:
        body = fetch.http_get(zim.BASE_URL).decode("utf-8", "replace")
        releases = zim.parse_catalog_listing(body, flavor)
        if not releases:
            raise RuntimeError(f"El índice de Kiwix no contiene ediciones {flavor} compatibles.")
    except Exception as error:
        if cached:
            return CatalogSnapshot(
                flavor=cached.flavor,
                releases=cached.releases,
                fetched_at=cached.fetched_at,
                stale=True,
                warning=str(error),
            )
        raise CatalogUnavailableError(
            "No se pudo consultar el catálogo de Kiwix. Comprueba la conexión e inténtalo de nuevo."
        ) from error

    snapshot = CatalogSnapshot(flavor, tuple(releases), now)
    _save_cache(path, _catalog_to_json(snapshot))
    return snapshot


def get_language_names(
    locale: str,
    *,
    refresh: bool = False,
    cache_dir: Path | str | None = None,
    max_age: timedelta = DEFAULT_CACHE_AGE,
) -> LanguageNames:
    """Devuelve nombres de idioma localizados a inglés o español, usando caché persistente."""
    locale = _normalize_locale(locale)
    if max_age < timedelta(0):
        raise ValueError("max_age no puede ser negativo.")
    root = Path(cache_dir) if cache_dir is not None else default_cache_dir()
    path = root / f"language-names-{locale}.json"
    cached = _load_names_cache(path, locale)
    now = datetime.now(timezone.utc)
    if cached and not refresh and now - cached.fetched_at <= max_age:
        return cached

    query = urllib.parse.urlencode({
        "action": "query",
        "meta": "siteinfo",
        "siprop": "languages",
        "siinlanguagecode": locale,
        "format": "json",
        "formatversion": "2",
    })
    try:
        response = json.loads(fetch.http_get(f"{LANGUAGE_INFO_URL}?{query}").decode("utf-8"))
        names = _parse_language_names(response)
        if not names:
            raise ValueError("La API no devolvió nombres de idiomas.")
    except Exception as error:
        if cached:
            return LanguageNames(locale, cached.names, cached.fetched_at, stale=True, warning=str(error))
        raise CatalogUnavailableError(
            "No se pudieron consultar los nombres de idiomas. Comprueba la conexión e inténtalo de nuevo."
        ) from error

    result = LanguageNames(locale, names, now)
    _save_cache(path, _names_to_json(result))
    return result


def language_name(lang: str, locale: str, names: LanguageNames | dict[str, str]) -> str:
    """Devuelve el nombre localizado o el código como alternativa."""
    code = normalize_lang(lang)
    _normalize_locale(locale)
    return names.get(code) or code


def _normalize_locale(locale: str) -> str:
    normalized = locale.strip().lower()
    if normalized not in {"en", "es"}:
        raise ValueError("El idioma de interfaz debe ser 'en' o 'es'.")
    return normalized


def _app_language_code(code: str) -> str:
    return "simple" if code == "en-simple" else code.replace("_", "-")


def _parse_language_names(payload: Any) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise ValueError("La respuesta de idiomas no es válida.")
    query = payload.get("query")
    languages = query.get("languages") if isinstance(query, dict) else None
    if not isinstance(languages, list):
        raise ValueError("La respuesta no contiene nombres de idiomas.")
    names: dict[str, str] = {}
    for language in languages:
        if not isinstance(language, dict):
            continue
        code = language.get("code")
        name = language.get("name")
        if isinstance(code, str) and _LANGUAGE_CODE.fullmatch(code) and isinstance(name, str) and name.strip():
            names[_app_language_code(code)] = name.strip()
    return names


def _catalog_to_json(snapshot: CatalogSnapshot) -> dict[str, Any]:
    return {
        "version": CATALOG_CACHE_VERSION,
        "flavor": snapshot.flavor,
        "fetched_at": snapshot.fetched_at.isoformat(),
        "releases": [
            {
                "filename": item.filename,
                "date": item.date,
                "lang": item.lang,
                "size_label": item.size_label,
            }
            for item in snapshot.releases
        ],
    }


def _names_to_json(names: LanguageNames) -> dict[str, Any]:
    return {
        "version": CATALOG_CACHE_VERSION,
        "locale": names.locale,
        "fetched_at": names.fetched_at.isoformat(),
        "names": names.names,
    }


def _load_catalog_cache(path: Path, flavor: str) -> CatalogSnapshot | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            return None
        if payload.get("version") != CATALOG_CACHE_VERSION or payload.get("flavor") != flavor:
            return None
        fetched_at = _parse_timestamp(payload["fetched_at"])
        values = payload["releases"]
        if not isinstance(values, list):
            return None
        releases = []
        for value in values:
            if not isinstance(value, dict):
                return None
            filename = value.get("filename")
            lang = value.get("lang")
            date = value.get("date")
            size_label = value.get("size_label")
            if not isinstance(filename, str) or Path(filename).name != filename:
                return None
            if not isinstance(lang, str) or not _LANGUAGE_CODE.fullmatch(lang):
                return None
            if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}", date):
                return None
            if size_label is not None and not isinstance(size_label, str):
                return None
            match = _CACHE_FILENAME.fullmatch(filename)
            if not match or match.group("flavor") != flavor or match.group("date") != date:
                return None
            expected_lang = _app_language_code(match.group("zim_lang"))
            if expected_lang != lang:
                return None
            releases.append(zim.ZimRelease(
                filename=filename,
                url=f"{zim.BASE_URL}{filename}",
                date=date,
                flavor=flavor,
                lang=lang,
                size_label=size_label,
            ))
        if not releases:
            return None
        return CatalogSnapshot(flavor, tuple(releases), fetched_at)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


def _load_names_cache(path: Path, locale: str) -> LanguageNames | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            return None
        if payload.get("version") != CATALOG_CACHE_VERSION or payload.get("locale") != locale:
            return None
        fetched_at = _parse_timestamp(payload["fetched_at"])
        values = payload.get("names")
        if not isinstance(values, dict):
            return None
        names = {
            code: name for code, name in values.items()
            if isinstance(code, str) and _LANGUAGE_CODE.fullmatch(code)
            and isinstance(name, str) and name.strip()
        }
        if not names:
            return None
        return LanguageNames(locale, names, fetched_at)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


def _parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str):
        raise ValueError("La fecha de caché no es válida.")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("La fecha de caché no incluye zona horaria.")
    return parsed.astimezone(timezone.utc)


def _save_cache(path: Path, payload: dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
    except OSError:
        # La lista descargada sigue siendo útil aunque no se pueda guardar la caché.
        return
