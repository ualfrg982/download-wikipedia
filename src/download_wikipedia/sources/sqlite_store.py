"""Almacén SQLite para las páginas del backend opcional `crawl`."""
from __future__ import annotations

import sqlite3
import zlib
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import urllib.parse


class CrawlStore:
    """Guarda HTML comprimido y permite buscar títulos descargados."""

    def __init__(self, database: Path | str):
        self.database = Path(database).expanduser()
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS pages ("
                "title TEXT PRIMARY KEY, category TEXT, depth INTEGER, "
                "status TEXT NOT NULL DEFAULT 'pending' "
                "CHECK(status IN ('pending', 'downloaded', 'error')), "
                "mimetype TEXT, content BLOB, last_error TEXT)"
            )
            columns = {row[1] for row in db.execute("PRAGMA table_info(pages)")}
            if "mimetype" not in columns:
                db.execute("ALTER TABLE pages ADD COLUMN mimetype TEXT")
            if "content" not in columns:
                db.execute("ALTER TABLE pages ADD COLUMN content BLOB")
            if "last_error" not in columns:
                db.execute("ALTER TABLE pages ADD COLUMN last_error TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS idx_pages_status_title ON pages(status, title)")
            with db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS crawl_state ("
                    "id INTEGER PRIMARY KEY CHECK(id = 1), lang TEXT NOT NULL, "
                    "continuation TEXT, complete INTEGER NOT NULL DEFAULT 0, "
                    "mode TEXT NOT NULL DEFAULT 'allpages', config TEXT "
                    "CHECK(complete IN (0, 1)))"
                )
                state_columns = {row[1] for row in db.execute("PRAGMA table_info(crawl_state)")}
                if "mode" not in state_columns:
                    db.execute("ALTER TABLE crawl_state ADD COLUMN mode TEXT NOT NULL DEFAULT 'allpages'")
                if "config" not in state_columns:
                    db.execute("ALTER TABLE crawl_state ADD COLUMN config TEXT")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS crawl_categories ("
                    "category TEXT PRIMARY KEY, depth INTEGER NOT NULL, continuation TEXT, "
                    "complete INTEGER NOT NULL DEFAULT 0 CHECK(complete IN (0, 1)))"
                )

    def add_page(self, title: str, content: bytes, mimetype: str = "text/html") -> None:
        """Inserta o reemplaza una página, guardando el contenido comprimido con zlib."""
        if not title.strip():
            raise ValueError("El título de la página no puede estar vacío.")
        compressed = zlib.compress(bytes(content), level=6)
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            with db:
                db.execute(
                    "INSERT INTO pages (title, status, mimetype, content) "
                    "VALUES (?, 'downloaded', ?, ?) "
                    "ON CONFLICT(title) DO UPDATE SET status='downloaded', "
                    "mimetype=excluded.mimetype, content=excluded.content, last_error=NULL",
                    (title, mimetype, compressed),
                )

    def mark_error(self, title: str, message: str) -> None:
        """Registra el error de una página para que se pueda reintentar después."""
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            with db:
                db.execute(
                    "UPDATE pages SET status='error', last_error=? WHERE title=?",
                    (message[:2000], title),
                )

    def next_pending_title(self, after: str | None = None) -> str | None:
        """Obtiene la siguiente página pendiente o fallida, ordenada por título."""
        query = "SELECT title FROM pages WHERE status IN ('pending', 'error')"
        parameters: tuple[str, ...] = ()
        if after is not None:
            query += " AND title > ?"
            parameters = (after,)
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            row = db.execute(query + " ORDER BY title LIMIT 1", parameters).fetchone()
        return row[0] if row else None

    def pending_count(self) -> int:
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            return db.execute(
                "SELECT COUNT(*) FROM pages WHERE status IN ('pending', 'error')"
            ).fetchone()[0]

    def get_page(self, title: str) -> tuple[bytes, str] | None:
        """Devuelve (contenido, MIME) o None si la página no está descargada."""
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            row = db.execute(
                "SELECT content, mimetype FROM pages WHERE title = ? AND status = 'downloaded'",
                (title,),
            ).fetchone()
        if row is None or row[0] is None or row[1] is None:
            return None
        try:
            return zlib.decompress(row[0]), row[1]
        except zlib.error as e:
            raise RuntimeError(f"El contenido comprimido de «{title}» está dañado.") from e

    def search_titles(self, query: str, *, limit: int = 20, offset: int = 0) -> list[str]:
        """Busca por subcadena en los títulos de páginas ya descargadas."""
        if not query.strip():
            return []
        if limit < 1 or offset < 0:
            raise ValueError("limit debe ser positivo y offset no puede ser negativo.")
        escaped = query.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        pattern = f"%{escaped}%"
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            rows = db.execute(
                "SELECT title FROM pages WHERE status = 'downloaded' AND title LIKE ? ESCAPE '!' "
                "ORDER BY title COLLATE NOCASE LIMIT ? OFFSET ?",
                (pattern, limit, offset),
            ).fetchall()
        return [row[0] for row in rows]

    def language(self) -> str | None:
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            row = db.execute("SELECT lang FROM crawl_state WHERE id = 1").fetchone()
        return row[0] if row else None

    def has_title(self, title: str) -> bool:
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            return db.execute(
                "SELECT 1 FROM pages WHERE title = ? AND status = 'downloaded' AND content IS NOT NULL",
                (title,),
            ).fetchone() is not None

    def random_title(self) -> str | None:
        with closing(sqlite3.connect(self.database, timeout=30)) as db:
            row = db.execute(
                "SELECT title FROM pages WHERE status = 'downloaded' AND content IS NOT NULL "
                "ORDER BY RANDOM() LIMIT 1"
            ).fetchone()
        return row[0] if row else None


@dataclass(frozen=True)
class StoredPage:
    path: str
    title: str


class CrawlContent:
    """Adaptador del almacén SQLite a la interfaz de contenido del visor."""

    has_fulltext_index = False

    def __init__(self, database: Path | str):
        self.store = CrawlStore(database)
        self.lang = self.store.language() or ""

    def metadata(self, key: str, default: str = "") -> str:
        if key == "Title":
            return f"Wikipedia ({self.lang})" if self.lang else default
        if key == "Source" and self.lang:
            return f"{self.lang}.wikipedia.org"
        return default

    def find(self, path: str) -> StoredPage | None:
        for title in (path, path.replace("_", " ")):
            if self.store.has_title(title):
                return StoredPage(title, title)
        return None

    def read(self, page: StoredPage) -> tuple[bytes, str]:
        result = self.store.get_page(page.path)
        if result is None:
            raise LookupError(f"La página «{page.title}» ya no está en el almacén.")
        return result

    def main_path(self) -> str | None:
        return None

    def random_path(self) -> str | None:
        return self.store.random_title()

    def suggest(self, query: str, limit: int = 10) -> list[tuple[str, str]]:
        return self.suggest_page(query, 0, limit)[0]

    def suggest_page(
        self, query: str, offset: int, limit: int
    ) -> tuple[list[tuple[str, str]], bool]:
        titles = self.store.search_titles(query, limit=limit + 1, offset=offset)
        has_next = len(titles) > limit
        return [(title, title) for title in titles[:limit]], has_next

    def fulltext(self, query: str, limit: int = 20) -> list[tuple[str, str]]:
        return []

    def fulltext_page(
        self, query: str, offset: int, limit: int
    ) -> tuple[list[tuple[str, str]], bool]:
        return [], False

    def page_info(self, path: str | None) -> dict[str, str | None]:
        page = self.find(path) if path else None
        web_url = None
        if page and self.lang:
            quoted = urllib.parse.quote(page.path, safe="/:")
            web_url = f"https://{self.lang}.wikipedia.org/wiki/{quoted}"
        return {"title": page.title if page else None, "date": None,
                "date_scope": "crawl", "web_url": web_url}
