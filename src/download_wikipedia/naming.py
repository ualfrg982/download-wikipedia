"""Validación del idioma y nombre de la carpeta de salida (WIKIPEDIA_ES, WIKIPEDIA_EN...)."""
from __future__ import annotations

import re

_LANG_RE = re.compile(r"^[a-z][a-z0-9-]{1,15}$")

# Código de idioma de Wikipedia -> código que usa Kiwix en el nombre del archivo ZIM.
# Ej.: la Simple English Wikipedia es «wikipedia_en_simple_all_nopic_AAAA-MM.zim».
ZIM_LANG_ALIASES = {"simple": "en-simple"}


def normalize_lang(lang: str) -> str:
    """Devuelve el código en minúsculas o lanza ValueError si no es válido."""
    code = lang.strip().lower()
    if not _LANG_RE.match(code):
        raise ValueError(
            f"Código de idioma no válido: {lang!r}. Usa el código de Wikipedia (es, en, fr, simple...)."
        )
    return code


def output_name(lang: str) -> str:
    """'es' -> 'WIKIPEDIA_ES'; 'be-tarask' -> 'WIKIPEDIA_BE_TARASK'."""
    return "WIKIPEDIA_" + normalize_lang(lang).upper().replace("-", "_")


def zim_lang_code(lang: str) -> str:
    """Código de idioma tal como aparece en los nombres de archivo ZIM."""
    code = normalize_lang(lang)
    if code in ZIM_LANG_ALIASES:
        return ZIM_LANG_ALIASES[code]
    return code.replace("-", "_")
