"""Enumeración de artículos para el backend opcional `crawl`. Ver docs/ROADMAP.md, fase 4."""
from __future__ import annotations

import json
import sqlite3
import urllib.parse
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from .. import fetch
from ..naming import normalize_lang

MAX_BATCH_SIZE = 500


@dataclass(frozen=True)
class AllPagesBatch:
    titles: list[str]
    continuation: dict[str, str] | None


@dataclass(frozen=True)
class CategoryMembersBatch:
    members: list[dict[str, object]]
    continuation: dict[str, str] | None


@dataclass(frozen=True)
class CrawlDownloadResult:
    total: int
    downloaded: int
    failed: int


class CrawlRequestError(RuntimeError):
    """Error de conexión/API que obliga a parar y reanudar más tarde."""


def all_pages(
    lang: str,
    *,
    batch_size: int = MAX_BATCH_SIZE,
    limit: int | None = None,
) -> Iterator[str]:
    """Enumera títulos del espacio principal, siguiendo todos los cursores `continue`.

    `limit` sirve para consumidores parciales y comprobaciones pequeñas; si no se da, recorre la
    lista completa. Cada página usa el User-Agent y los reintentos comunes del proyecto.
    """
    code = normalize_lang(lang)
    if not 1 <= batch_size <= MAX_BATCH_SIZE:
        raise ValueError(f"batch_size debe estar entre 1 y {MAX_BATCH_SIZE}.")
    if limit is not None and limit < 0:
        raise ValueError("limit no puede ser negativo.")
    if limit == 0:
        return

    emitted = 0
    for batch in all_pages_batches(code, batch_size=batch_size):
        for title in batch.titles:
            yield title
            emitted += 1
            if limit is not None and emitted >= limit:
                return


def all_pages_batches(
    lang: str,
    *,
    batch_size: int = MAX_BATCH_SIZE,
    continuation: dict[str, str] | None = None,
) -> Iterator[AllPagesBatch]:
    """Devuelve lotes con el cursor siguiente para persistir una enumeración reanudable."""
    code = normalize_lang(lang)
    if not 1 <= batch_size <= MAX_BATCH_SIZE:
        raise ValueError(f"batch_size debe estar entre 1 y {MAX_BATCH_SIZE}.")
    if continuation is not None and not all(
        isinstance(key, str) and isinstance(value, str) for key, value in continuation.items()
    ):
        raise ValueError("continuation debe ser un diccionario de cadenas.")

    endpoint = f"https://{code}.wikipedia.org/w/api.php"
    params: dict[str, str] = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "list": "allpages",
        "apnamespace": "0",
        "apfilterredir": "nonredirects",
        "aplimit": str(batch_size),
    }
    seen_continues: set[tuple[tuple[str, str], ...]] = set()
    if continuation:
        cursor = tuple(sorted(continuation.items()))
        seen_continues.add(cursor)
        params.update(continuation)

    while True:
        url = endpoint + "?" + urllib.parse.urlencode(params)
        try:
            response = json.loads(fetch.http_get(url).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise RuntimeError(f"La API de Wikipedia para {code} devolvió JSON no válido.") from e
        if not isinstance(response, dict):
            raise RuntimeError(f"La API de Wikipedia para {code} devolvió una respuesta no válida.")
        if error := response.get("error"):
            code_name = error.get("code", "error") if isinstance(error, dict) else "error"
            detail = error.get("info", "sin detalle") if isinstance(error, dict) else str(error)
            raise RuntimeError(f"Error de la API de Wikipedia ({code_name}): {detail}")
        query = response.get("query")
        if not isinstance(query, dict):
            raise RuntimeError(f"La respuesta de la API de Wikipedia para {code} no contiene una consulta válida.")
        pages = query.get("allpages")
        if not isinstance(pages, list):
            raise RuntimeError(f"La respuesta de la API de Wikipedia para {code} no contiene `allpages`.")
        titles = []
        for page in pages:
            title = page.get("title") if isinstance(page, dict) else None
            if not isinstance(title, str):
                raise RuntimeError(f"La API de Wikipedia para {code} devolvió un título no válido.")
            titles.append(title)
        next_cursor = response.get("continue")
        if next_cursor is None:
            yield AllPagesBatch(titles, None)
            return
        if not isinstance(next_cursor, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in next_cursor.items()
        ):
            raise RuntimeError(f"La API de Wikipedia para {code} devolvió un cursor `continue` no válido.")
        cursor = tuple(sorted(next_cursor.items()))
        if cursor in seen_continues:
            raise RuntimeError(f"La API de Wikipedia para {code} repitió el cursor `continue`.")
        seen_continues.add(cursor)
        yield AllPagesBatch(titles, next_cursor)
        params.update(next_cursor)


def category_members_batches(
    lang: str,
    category: str,
    *,
    batch_size: int = MAX_BATCH_SIZE,
    continuation: dict[str, str] | None = None,
) -> Iterator[CategoryMembersBatch]:
    """Enumera miembros directos de una categoría y conserva el cursor de la API."""
    code = normalize_lang(lang)
    if not 1 <= batch_size <= MAX_BATCH_SIZE:
        raise ValueError(f"batch_size debe estar entre 1 y {MAX_BATCH_SIZE}.")
    name = category.strip()
    if name.startswith("Category:"):
        name = name[len("Category:"):].strip()
    if not name:
        raise ValueError("El nombre de categoría no puede estar vacío.")
    if continuation is not None and not all(
        isinstance(key, str) and isinstance(value, str) for key, value in continuation.items()
    ):
        raise ValueError("continuation debe ser un diccionario de cadenas.")

    params: dict[str, str] = {
        "action": "query", "format": "json", "formatversion": "2",
        "list": "categorymembers", "cmtitle": f"Category:{name}",
        "cmtype": "page|subcat", "cmprop": "title|type", "cmlimit": str(batch_size),
        "maxlag": "5",
    }
    endpoint = f"https://{code}.wikipedia.org/w/api.php"
    seen: set[tuple[tuple[str, str], ...]] = set()
    if continuation:
        cursor = tuple(sorted(continuation.items()))
        seen.add(cursor)
        params.update(continuation)
    while True:
        url = endpoint + "?" + urllib.parse.urlencode(params)
        try:
            response = json.loads(fetch.http_get(url).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise RuntimeError(f"La API de Wikipedia para {code} devolvió JSON no válido.") from e
        if not isinstance(response, dict):
            raise RuntimeError(f"La API de Wikipedia para {code} devolvió una respuesta no válida.")
        if error := response.get("error"):
            error_code = error.get("code", "error") if isinstance(error, dict) else "error"
            detail = error.get("info", "sin detalle") if isinstance(error, dict) else str(error)
            raise RuntimeError(f"Error de la API de Wikipedia ({error_code}): {detail}")
        query = response.get("query")
        members = query.get("categorymembers") if isinstance(query, dict) else None
        if not isinstance(members, list):
            raise RuntimeError(f"La respuesta de la API para {code} no contiene `categorymembers`.")
        if any(not isinstance(member, dict) or not isinstance(member.get("title"), str)
               or not isinstance(member.get("ns"), int) for member in members):
            raise RuntimeError(f"La API de Wikipedia para {code} devolvió miembros no válidos.")
        next_cursor = response.get("continue")
        if next_cursor is not None:
            if not isinstance(next_cursor, dict) or not all(
                isinstance(key, str) and isinstance(value, str) for key, value in next_cursor.items()
            ):
                raise RuntimeError(f"La API de Wikipedia para {code} devolvió un cursor no válido.")
            cursor = tuple(sorted(next_cursor.items()))
            if cursor in seen:
                raise RuntimeError(f"La API de Wikipedia para {code} repitió el cursor `continue`.")
            seen.add(cursor)
        yield CategoryMembersBatch(members, next_cursor)
        if next_cursor is None:
            return
        params.update(next_cursor)

def enumerate_to_sqlite(
    lang: str,
    database: Path | str,
    *,
    batch_size: int = MAX_BATCH_SIZE,
) -> int:
    """Guarda títulos y cursor de API juntos para continuar tras errores o interrupciones."""
    code = normalize_lang(lang)
    if not 1 <= batch_size <= MAX_BATCH_SIZE:
        raise ValueError(f"batch_size debe estar entre 1 y {MAX_BATCH_SIZE}.")
    database = Path(database).expanduser()
    database.parent.mkdir(parents=True, exist_ok=True)

    from .sqlite_store import CrawlStore

    CrawlStore(database)
    with closing(sqlite3.connect(database, timeout=30)) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS pages ("
            "title TEXT PRIMARY KEY, category TEXT, depth INTEGER, "
            "status TEXT NOT NULL DEFAULT 'pending' "
            "CHECK(status IN ('pending', 'downloaded', 'error')))"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS crawl_state ("
            "id INTEGER PRIMARY KEY CHECK(id = 1), lang TEXT NOT NULL, "
            "continuation TEXT, complete INTEGER NOT NULL DEFAULT 0 "
            "CHECK(complete IN (0, 1)))"
        )
        state = db.execute(
            "SELECT lang, continuation, complete, mode FROM crawl_state WHERE id = 1"
        ).fetchone()
        if state and state[0] != code:
            raise ValueError(f"La base de datos ya contiene una enumeración del idioma {state[0]}.")
        if state and state[3] != "allpages":
            raise ValueError("La base de datos ya usa un modo de enumeración por categorías.")
        if state is None:
            with db:
                db.execute("INSERT INTO crawl_state (id, lang) VALUES (1, ?)", (code,))
            state = (code, None, 0)
        if state[2]:
            return db.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
        start = json.loads(state[1]) if state[1] else None

        for batch in all_pages_batches(code, batch_size=batch_size, continuation=start):
            next_cursor = (
                json.dumps(batch.continuation, ensure_ascii=False, sort_keys=True)
                if batch.continuation is not None else None
            )
            with db:
                db.executemany(
                    "INSERT OR IGNORE INTO pages (title) VALUES (?)",
                    ((title,) for title in batch.titles),
                )
                db.execute(
                    "UPDATE crawl_state SET continuation = ?, complete = ? WHERE id = 1",
                    (next_cursor, int(batch.continuation is None)),
                )
        return db.execute("SELECT COUNT(*) FROM pages").fetchone()[0]


def enumerate_categories_to_sqlite(
    lang: str,
    database: Path | str,
    categories: list[str],
    *,
    max_depth: int = 1,
    batch_size: int = MAX_BATCH_SIZE,
) -> int:
    """Enumera artículos de categorías y subcategorías hasta `max_depth`, reanudable."""
    from .sqlite_store import CrawlStore

    code = normalize_lang(lang)
    if not 1 <= batch_size <= MAX_BATCH_SIZE:
        raise ValueError(f"batch_size debe estar entre 1 y {MAX_BATCH_SIZE}.")
    if max_depth < 0:
        raise ValueError("depth no puede ser negativo.")
    normalized = []
    for category in categories:
        name = category.strip()
        if name.startswith("Category:"):
            name = name[len("Category:"):].strip()
        if not name:
            raise ValueError("Las categorías no pueden estar vacías.")
        normalized.append(name)
    if not normalized:
        raise ValueError("Indica al menos una categoría.")
    normalized = sorted(set(normalized), key=str.casefold)
    config = json.dumps({"categories": normalized, "max_depth": max_depth}, ensure_ascii=False,
                        sort_keys=True)
    database = Path(database).expanduser()
    database.parent.mkdir(parents=True, exist_ok=True)
    CrawlStore(database)
    with closing(sqlite3.connect(database, timeout=30)) as db:
        state = db.execute("SELECT lang, complete, mode, config FROM crawl_state WHERE id = 1").fetchone()
        if state:
            if state[0] != code:
                raise ValueError(f"La base de datos ya contiene una enumeración del idioma {state[0]}.")
            if state[2] != "category" or state[3] != config:
                raise ValueError("La selección de categorías o profundidad no coincide con la base existente.")
        else:
            with db:
                db.execute("INSERT INTO crawl_state (id, lang, mode, config) VALUES (1, ?, 'category', ?)",
                           (code, config))
                db.executemany("INSERT INTO crawl_categories (category, depth) VALUES (?, 0)",
                               ((name,) for name in normalized))
        if state and state[1]:
            return db.execute("SELECT COUNT(*) FROM pages").fetchone()[0]

        while True:
            row = db.execute(
                "SELECT category, depth, continuation FROM crawl_categories "
                "WHERE complete = 0 ORDER BY depth, category LIMIT 1"
            ).fetchone()
            if row is None:
                with db:
                    db.execute("UPDATE crawl_state SET complete = 1 WHERE id = 1")
                break
            category, depth, raw_cursor = row
            cursor = json.loads(raw_cursor) if raw_cursor else None
            for batch in category_members_batches(code, category, batch_size=batch_size,
                                                   continuation=cursor):
                next_cursor = (json.dumps(batch.continuation, ensure_ascii=False, sort_keys=True)
                               if batch.continuation is not None else None)
                with db:
                    for member in batch.members:
                        title = member["title"]
                        namespace = member["ns"]
                        kind = member.get("type")
                        if namespace == 0 and kind != "subcat":
                            db.execute("INSERT OR IGNORE INTO pages (title, category, depth) VALUES (?, ?, ?)",
                                       (title, category, depth))
                        elif namespace == 14 and depth < max_depth:
                            child = title.split(":", 1)[-1].strip()
                            if child:
                                db.execute("INSERT OR IGNORE INTO crawl_categories (category, depth) VALUES (?, ?)",
                                           (child, depth + 1))
                    db.execute("UPDATE crawl_categories SET continuation = ?, complete = ? WHERE category = ?",
                               (next_cursor, int(batch.continuation is None), category))
        return db.execute("SELECT COUNT(*) FROM pages").fetchone()[0]


def parse_page_html(lang: str, title: str) -> bytes:
    """Obtiene el HTML renderizado de una página mediante `action=parse`."""
    code = normalize_lang(lang)
    params = urllib.parse.urlencode({
        "action": "parse",
        "page": title,
        "prop": "text",
        "format": "json",
        "formatversion": "2",
        "maxlag": "5",
    })
    url = f"https://{code}.wikipedia.org/w/api.php?{params}"
    try:
        body = fetch.http_get(url)
    except Exception as e:
        raise CrawlRequestError(f"No se pudo consultar la API para «{title}»: {e}") from e
    try:
        response = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise CrawlRequestError(f"La API no devolvió JSON válido para «{title}».") from e
    if not isinstance(response, dict):
        raise CrawlRequestError(f"La API devolvió una respuesta no válida para «{title}».")
    if error := response.get("error"):
        code_name = error.get("code", "error") if isinstance(error, dict) else "error"
        detail = error.get("info", "sin detalle") if isinstance(error, dict) else str(error)
        if code_name in {"maxlag", "readonly", "ratelimited", "internal_api_error_DBConnectionError"}:
            raise CrawlRequestError(f"La API pide detener temporalmente las consultas ({code_name}): {detail}")
        raise RuntimeError(f"Error de la API ({code_name}): {detail}")
    parsed = response.get("parse")
    html = parsed.get("text") if isinstance(parsed, dict) else None
    if isinstance(html, dict):  # Compatibilidad con el formato anterior a formatversion=2.
        html = html.get("*")
    if not isinstance(html, str):
        raise CrawlRequestError(f"La API no devolvió HTML para «{title}».")
    return html.encode("utf-8")


def download_pending_pages(
    database: Path | str,
    *,
    progress: Callable[[int, int], None] | None = None,
) -> CrawlDownloadResult:
    """Descarga páginas pendientes; persiste éxitos y errores para poder reanudar."""
    from .sqlite_store import CrawlStore

    store = CrawlStore(database)
    lang = store.language()
    if not lang:
        raise ValueError("La base SQLite no tiene un idioma de crawl registrado.")
    lang = normalize_lang(lang)
    total = store.pending_count()
    done = downloaded = failed = 0
    previous: str | None = None
    while title := store.next_pending_title(previous):
        previous = title
        try:
            store.add_page(title, parse_page_html(lang, title))
            downloaded += 1
        except CrawlRequestError as e:
            store.mark_error(title, str(e))
            raise
        except Exception as e:
            store.mark_error(title, str(e))
            failed += 1
        done += 1
        if progress is not None:
            progress(done, total)
    return CrawlDownloadResult(total, downloaded, failed)


def run(
    lang: str,
    database: Path | str,
    *,
    batch_size: int = MAX_BATCH_SIZE,
    progress: Callable[[int, int], None] | None = None,
    categories: list[str] | None = None,
    depth: int = 1,
) -> CrawlDownloadResult:
    """Enumera y descarga artículos, reanudando desde el checkpoint SQLite."""
    code = normalize_lang(lang)
    if categories is None:
        count = enumerate_to_sqlite(code, database, batch_size=batch_size)
    else:
        count = enumerate_categories_to_sqlite(
            code, database, categories, max_depth=depth, batch_size=batch_size
        )
    print(f"Artículos enumerados: {count}")
    return download_pending_pages(database, progress=progress)
