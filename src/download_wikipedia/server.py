"""Visor local: sirve un archivo .zim en http://127.0.0.1:PUERTO (sin Kiwix).

Rutas:
  /                  página con barra de búsqueda fija y el artículo dentro de un iframe
  /home              portada del visor (título del ZIM, enlaces)
  /wiki/<ruta ZIM>   contenido del ZIM (artículos, CSS, JS...). Los enlaces relativos de los
                     artículos funcionan tal cual porque se conserva la ruta del ZIM.
  /search?q=         resultados: coincidencias por título + texto completo (si el ZIM tiene índice)
  /api/suggest?q=    autocompletado por título (JSON)
  /random            artículo aleatorio

Validar con un ZIM real (ver docs/ROADMAP.md, fase 2): la estructura de rutas y enlaces de
los ZIM de Wikipedia se ha probado solo con un ZIM sintético.
"""
from __future__ import annotations

import html
import json
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_REDIRECTS = 10


class ZimContent:
    """Capa fina sobre libzim: búsqueda de entradas, redirecciones, sugerencias y texto completo."""

    def __init__(self, zim_path: Path):
        try:
            from libzim.reader import Archive
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("Falta libzim (pip install libzim; requiere Python >= 3.11).") from e
        self.zim_path = Path(zim_path)
        self.archive = Archive(str(zim_path))

    def metadata(self, key: str, default: str = "") -> str:
        try:
            return bytes(self.archive.get_metadata(key)).decode("utf-8")
        except Exception:
            return default

    def _resolve(self, entry):
        for _ in range(MAX_REDIRECTS):
            if not entry.is_redirect:
                return entry
            entry = entry.get_redirect_entry()
        return None

    def find(self, path: str):
        """Entrada final (siguiendo redirecciones) o None. Prueba también con prefijo «A/» (ZIM antiguos)."""
        for candidate in (path, "A/" + path):
            if self.archive.has_entry_by_path(candidate):
                return self._resolve(self.archive.get_entry_by_path(candidate))
        return None

    def read(self, entry) -> tuple[bytes, str]:
        item = entry.get_item()
        return bytes(item.content), item.mimetype

    def main_path(self) -> str | None:
        if not self.archive.has_main_entry:
            return None
        entry = self._resolve(self.archive.main_entry)
        return entry.path if entry else None

    def random_path(self) -> str | None:
        try:
            return self.archive.get_random_entry().path
        except Exception:
            return None

    def _title_of(self, path: str) -> str:
        try:
            return self.archive.get_entry_by_path(path).title or path
        except Exception:
            return path

    def suggest(self, query: str, limit: int = 10) -> list[tuple[str, str]]:
        if not query.strip():
            return []
        from libzim.suggestion import SuggestionSearcher

        result = SuggestionSearcher(self.archive).suggest(query)
        paths = [getattr(r, "path", r) for r in result.get_results(0, limit)]
        return [(p, self._title_of(p)) for p in paths]

    def fulltext(self, query: str, limit: int = 20) -> list[tuple[str, str]]:
        if not query.strip() or not self.archive.has_fulltext_index:
            return []
        from libzim.search import Query, Searcher

        search = Searcher(self.archive).search(Query().set_query(query))
        paths = [getattr(r, "path", r) for r in search.get_results(0, limit)]
        return [(p, self._title_of(p)) for p in paths]


def _wiki_url(path: str) -> str:
    return "/wiki/" + urllib.parse.quote(path, safe="/")


_STYLE = (
    "body{font-family:system-ui,sans-serif;max-width:48rem;margin:2rem auto;padding:0 1rem;line-height:1.5}"
    "a{color:#0645ad}li{margin:.25rem 0}.muted{color:#666}"
)


def _page(title: str, body: str) -> bytes:
    return (
        f'<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
        f"<style>{_STYLE}</style></head><body>{body}</body></html>"
    ).encode("utf-8")


_SHELL = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>__TITLE__</title>
<style>
html,body{height:100%;margin:0;font-family:system-ui,sans-serif}
body{display:flex;flex-direction:column}
header{display:flex;gap:.5rem;align-items:center;padding:.5rem .75rem;background:#f0f0f0;border-bottom:1px solid #ccc}
header button,header a.btn{border:1px solid #bbb;background:#fff;border-radius:.4rem;padding:.3rem .6rem;cursor:pointer;text-decoration:none;color:#222}
form{flex:1;display:flex}input{flex:1;padding:.4rem .6rem;border:1px solid #bbb;border-radius:.4rem;font-size:1rem}
iframe{flex:1;border:0;width:100%}
</style></head><body>
<header>
  <a class="btn" href="#" id="home" title="Inicio">⌂</a>
  <button id="back" title="Atrás">←</button><button id="fwd" title="Adelante">→</button>
  <button id="rnd" title="Artículo aleatorio">🎲</button>
  <form id="f"><input id="q" type="search" placeholder="Buscar en __TITLE__…" autocomplete="off" list="sug">
  <datalist id="sug"></datalist></form>
</header>
<iframe id="c" name="c" title="Contenido"></iframe>
<script>
const c=document.getElementById('c'),q=document.getElementById('q'),sug=document.getElementById('sug');
let map={},timer=null;
function setSrc(p){ if(c.contentWindow.location.pathname+c.contentWindow.location.search!==p) c.src=p; }
function fromHash(){ const h=decodeURIComponent(location.hash.slice(1)); c.src=h||'/home'; }
c.addEventListener('load',()=>{
  try{
    const l=c.contentWindow.location, p=l.pathname+l.search;
    history.replaceState(null,'',p==='/home'?'#':'#'+encodeURI(p));
    document.title=c.contentDocument.title||document.title;
  }catch(e){}
});
window.addEventListener('hashchange',()=>{ const h=decodeURIComponent(location.hash.slice(1)); if(h) setSrc(h); else setSrc('/home'); });
document.getElementById('home').addEventListener('click',e=>{e.preventDefault();c.src='/home';});
document.getElementById('back').addEventListener('click',()=>c.contentWindow.history.back());
document.getElementById('fwd').addEventListener('click',()=>c.contentWindow.history.forward());
document.getElementById('rnd').addEventListener('click',()=>{c.src='/random';});
document.getElementById('f').addEventListener('submit',e=>{
  e.preventDefault(); const v=q.value.trim(); if(!v) return;
  c.src = map[v] ? map[v] : '/search?q='+encodeURIComponent(v);
});
q.addEventListener('input',()=>{
  clearTimeout(timer); const v=q.value.trim(); if(v.length<2) return;
  timer=setTimeout(async()=>{
    try{
      const r=await fetch('/api/suggest?q='+encodeURIComponent(v)); const data=await r.json();
      map={}; sug.innerHTML='';
      for(const s of data){ map[s.title]=s.url; const o=document.createElement('option'); o.value=s.title; sug.appendChild(o); }
    }catch(e){}
  },150);
});
fromHash();
</script></body></html>"""


def make_handler(content: ZimContent):
    title = content.metadata("Title", content.zim_path.stem)

    class Handler(BaseHTTPRequestHandler):
        server_version = "download-wikipedia"

        def log_message(self, fmt, *args):  # silencioso por defecto
            pass

        # -- utilidades --------------------------------------------------
        def _send(self, status: int, body: bytes, ctype: str = "text/html; charset=utf-8", cache: str | None = None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            if cache:
                self.send_header("Cache-Control", cache)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _redirect(self, location: str):
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _not_found(self, what: str):
            self._send(HTTPStatus.NOT_FOUND, _page("No encontrado", f"<h1>No encontrado</h1><p>{html.escape(what)}</p>"))

        # -- rutas -------------------------------------------------------
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            route = parsed.path
            params = urllib.parse.parse_qs(parsed.query)
            if route == "/":
                self._send(HTTPStatus.OK, _SHELL.replace("__TITLE__", html.escape(title)).encode("utf-8"))
            elif route == "/home":
                self._home()
            elif route == "/random":
                p = content.random_path()
                self._redirect(_wiki_url(p)) if p else self._not_found("Este archivo no tiene artículos.")
            elif route == "/search":
                self._search(params.get("q", [""])[0])
            elif route == "/api/suggest":
                self._suggest(params.get("q", [""])[0])
            elif route.startswith("/wiki/"):
                self._wiki(urllib.parse.unquote(route[len("/wiki/"):]))
            else:
                self._not_found(route)

        def _home(self):
            main = content.main_path()
            desc = content.metadata("Description")
            date = content.metadata("Date")
            body = f"<h1>{html.escape(title)}</h1>"
            if desc:
                body += f"<p>{html.escape(desc)}</p>"
            if date:
                body += f'<p class="muted">Edición: {html.escape(date)}</p>'
            if main:
                body += f'<p><a href="{_wiki_url(main)}">Ir a la portada del archivo</a> · <a href="/random">Artículo aleatorio</a></p>'
            body += '<p class="muted">Usa la barra superior para buscar.</p>'
            self._send(HTTPStatus.OK, _page(title, body))

        def _wiki(self, path: str):
            entry = content.find(path)
            if entry is None:
                return self._not_found(f"«{path}» no está en este archivo.")
            if entry.path != path:  # redirección o prefijo antiguo: ir a la ruta canónica
                return self._redirect(_wiki_url(entry.path))
            data, mimetype = content.read(entry)
            ctype = f"{mimetype}; charset=utf-8" if mimetype.startswith("text/") else mimetype
            self._send(HTTPStatus.OK, data, ctype, cache="public, max-age=86400")

        def _suggest(self, query: str):
            data = [{"title": t, "url": _wiki_url(p)} for p, t in content.suggest(query)]
            self._send(HTTPStatus.OK, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _search(self, query: str):
            query = query.strip()
            body = f"<h1>Buscar</h1><p>Consulta: <b>{html.escape(query)}</b></p>"
            if query:
                titles = content.suggest(query, 10)
                body += "<h2>Coincidencias por título</h2>"
                body += "<ul>" + "".join(f'<li><a href="{_wiki_url(p)}">{html.escape(t)}</a></li>' for p, t in titles) + "</ul>" if titles else "<p class='muted'>Sin coincidencias.</p>"
                if content.archive.has_fulltext_index:
                    seen = {p for p, _ in titles}
                    texts = [(p, t) for p, t in content.fulltext(query, 20) if p not in seen]
                    body += "<h2>En el texto</h2>"
                    body += "<ul>" + "".join(f'<li><a href="{_wiki_url(p)}">{html.escape(t)}</a></li>' for p, t in texts) + "</ul>" if texts else "<p class='muted'>Sin resultados.</p>"
                else:
                    body += "<p class='muted'>Este archivo no incluye índice de texto completo.</p>"
            self._send(HTTPStatus.OK, _page("Buscar", body))

    return Handler


def create_server(zim_path: Path, host: str = "127.0.0.1", port: int = 8080) -> ThreadingHTTPServer:
    content = ZimContent(zim_path)
    return ThreadingHTTPServer((host, port), make_handler(content))


def serve_forever(zim_path: Path, host: str = "127.0.0.1", port: int = 8080) -> None:
    httpd = create_server(zim_path, host, port)
    shown = "localhost" if host in ("127.0.0.1", "0.0.0.0") else host
    print(f"Sirviendo {zim_path.name} en http://{shown}:{httpd.server_address[1]}/  (Ctrl+C para parar)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nParado.")
    finally:
        httpd.server_close()
