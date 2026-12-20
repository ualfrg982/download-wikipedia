"""Visor local: sirve un archivo .zim en http://127.0.0.1:PUERTO (sin Kiwix).

Rutas:
  /                  página con barra de búsqueda fija y el artículo dentro de un iframe
  /home              portada del visor (título del ZIM, enlaces)
  /wiki/<ruta ZIM>   contenido del ZIM (artículos, CSS, JS...). Los enlaces relativos de los
                     artículos funcionan tal cual porque se conserva la ruta del ZIM.
  /search?q=         resultados: coincidencias por título + texto completo (si el ZIM tiene índice)
  /api/suggest?q=    autocompletado por título (JSON)
  /api/page-info     fecha de la copia y URL pública del artículo actual (JSON)
  /random            artículo aleatorio

Validar con un ZIM real (ver docs/ROADMAP.md, fase 2): la estructura de rutas y enlaces de
los ZIM de Wikipedia se ha probado solo con un ZIM sintético.
"""
from __future__ import annotations

import gc
import html
import json
import platform
import re
import shutil
import subprocess
import sys
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_REDIRECTS = 10
_EXTERNAL_LINK_STYLE = """<style id="download-wikipedia-external-link-style">
a[href^="http://"],a[href^="https://"]{text-decoration:line-through;text-decoration-color:#8a4b08}
</style>""".encode("utf-8")


def _inject_external_link_hint(data: bytes) -> bytes:
    """Tacha los enlaces HTTP(S) en las páginas HTML del ZIM."""
    return re.sub(br"</head\s*>", _EXTERNAL_LINK_STYLE + b"</head>", data, count=1, flags=re.IGNORECASE)


def _is_wsl() -> bool:
    release = platform.release().lower()
    return "microsoft" in release or "wsl" in release


def _open_browser(url: str) -> bool:
    """Abre una URL en una pestaña nueva, usando Explorer desde WSL si está disponible."""
    if _is_wsl() and (explorer := shutil.which("explorer.exe")):
        try:
            subprocess.Popen([explorer, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            pass
    try:
        return webbrowser.open(url, new=2)
    except Exception:
        return False


class ZimContent:
    """Capa fina sobre libzim: búsqueda de entradas, redirecciones, sugerencias y texto completo."""

    def __init__(self, zim_path: Path):
        try:
            # libzim es una extensión Cython que crea reader/search/suggestion
            # al inicializarse. El acceso desde el módulo raíz también funciona
            # dentro del ejecutable congelado por PyInstaller.
            import libzim

            Archive = libzim.reader.Archive
        except (ImportError, AttributeError) as e:  # pragma: no cover
            raise RuntimeError(
                f"No se pudo cargar libzim ({e}). En una instalación Python, comprueba `pip install libzim`."
            ) from e
        self.zim_path = Path(zim_path)
        self.archive = Archive(str(zim_path))


    def metadata(self, key: str, default: str = "") -> str:
        try:
            return bytes(self.archive.get_metadata(key)).decode("utf-8")
        except Exception:
            return default

    @property
    def has_fulltext_index(self) -> bool:
        return bool(self.archive.has_fulltext_index)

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
        return self.suggest_page(query, 0, limit)[0]

    def suggest_page(self, query: str, offset: int, limit: int) -> tuple[list[tuple[str, str]], bool]:
        if not query.strip():
            return [], False
        import libzim

        SuggestionSearcher = libzim.suggestion.SuggestionSearcher

        result = SuggestionSearcher(self.archive).suggest(query)
        paths = [getattr(r, "path", r) for r in result.get_results(offset, limit)]
        has_next = bool(list(result.get_results(offset + limit, 1)))
        return [(p, self._title_of(p)) for p in paths], has_next

    def fulltext(self, query: str, limit: int = 20) -> list[tuple[str, str]]:
        return self.fulltext_page(query, 0, limit)[0]

    def fulltext_page(self, query: str, offset: int, limit: int) -> tuple[list[tuple[str, str]], bool]:
        if not query.strip() or not self.archive.has_fulltext_index:
            return [], False
        import libzim

        Query = libzim.search.Query
        Searcher = libzim.search.Searcher

        search = Searcher(self.archive).search(Query().set_query(query))
        paths = [getattr(r, "path", r) for r in search.get_results(offset, limit)]
        has_next = bool(list(search.get_results(offset + limit, 1)))
        return [(p, self._title_of(p)) for p in paths], has_next

    def page_info(self, path: str | None) -> dict[str, str | None]:
        """Devuelve fecha de la copia y URL pública para una entrada HTML del ZIM."""
        title = None
        web_url = None
        if path:
            entry = self.find(path)
            if entry:
                item = entry.get_item()
                if item.mimetype == "text/html":
                    title = entry.title or entry.path
                    source = self.metadata("Source").strip()
                    if source and "://" not in source:
                        source = "https://" + source
                    parsed = urllib.parse.urlsplit(source)
                    hostname = (parsed.hostname or "").lower()
                    if parsed.scheme in ("http", "https") and (
                        hostname == "wikipedia.org" or hostname.endswith(".wikipedia.org")
                    ):
                        page = urllib.parse.quote(entry.path, safe="/:")
                        web_url = f"https://{hostname}/wiki/{page}"
        return {"title": title, "date": self.metadata("Date") or None,
                "date_scope": "zim", "web_url": web_url}


def _wiki_url(path: str) -> str:
    return "/wiki/" + urllib.parse.quote(path, safe="/")


_STYLE = (
    "body{font-family:system-ui,sans-serif;max-width:48rem;margin:2rem auto;padding:0 1rem;line-height:1.5}"
    "a{color:#0645ad}li{margin:.25rem 0}.muted{color:#666}"
    ".home-search{margin:2rem 0}.home-search label{display:block;font-size:1.25rem;font-weight:600;margin-bottom:.5rem}"
    ".home-search div{display:flex;gap:.5rem}.home-search input{flex:1;min-width:0;padding:.65rem;font-size:1.1rem}"
    ".home-search button{padding:.65rem 1rem;font-size:1.1rem;cursor:pointer}"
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
header{position:relative}
header button,header a.btn{border:1px solid #bbb;background:#fff;border-radius:.4rem;padding:.3rem .6rem;cursor:pointer;text-decoration:none;color:#222}
form{flex:1;display:flex}input{flex:1;padding:.4rem .6rem;border:1px solid #bbb;border-radius:.4rem;font-size:1rem}
button.tool{font-size:1.1rem;min-width:2.2rem}
#info-pop{position:absolute;right:.75rem;top:calc(100% + .4rem);z-index:5;max-width:22rem;padding:.75rem 1rem;background:#fff;border:1px solid #aaa;border-radius:.5rem;box-shadow:0 2px 8px #0003;white-space:pre-line;line-height:1.4}
[hidden]{display:none!important}
iframe{flex:1;border:0;width:100%}
</style></head><body>
<header>
  <a class="btn" href="#" id="home" title="Inicio">⌂</a>
  <button id="back" title="Atrás">←</button><button id="fwd" title="Adelante">→</button>
  <button id="rnd" title="Artículo aleatorio">🎲</button>
  <form id="f"><input id="q" type="search" placeholder="Buscar en __TITLE__…" autocomplete="off" list="sug">
  <datalist id="sug"></datalist></form>
  <button class="tool" id="info" title="Información de la copia" aria-label="Información de la copia" aria-controls="info-pop" aria-expanded="false">ⓘ</button>
  <a class="btn tool" id="web" href="#" target="_blank" rel="noopener noreferrer" title="Ver página actual en Wikipedia" aria-label="Ver página actual en Wikipedia" hidden>🔗</a>
  <aside id="info-pop" role="status" hidden></aside>
</header>
<iframe id="c" name="c" title="Contenido"></iframe>
<script>
const c=document.getElementById('c'),q=document.getElementById('q'),sug=document.getElementById('sug');
const infoButton=document.getElementById('info'),infoPop=document.getElementById('info-pop'),webButton=document.getElementById('web');
let map={},timer=null;
function setSrc(p){ if(c.contentWindow.location.pathname+c.contentWindow.location.search!==p) c.src=p; }
function fromHash(){ const h=decodeURIComponent(location.hash.slice(1)); c.src=h||'/home'; }
function formatDate(value){ const d=new Date(value); return Number.isNaN(d.getTime())?value:d.toLocaleDateString('es-ES',{day:'numeric',month:'long',year:'numeric'}); }
async function updatePageTools(){
  try{
    const route=c.contentWindow.location.pathname;
    const r=await fetch('/api/page-info?route='+encodeURIComponent(route)),data=await r.json();
    const title=data.title?data.title+'\\n':'';
    const date=data.date?formatDate(data.date):'desconocida';
    infoPop.textContent=title+'Fecha de la copia sin conexión: '+date+'\\nEl ZIM no incluye la fecha de revisión individual de esta página.';
    webButton.hidden=!data.web_url;
    if(data.web_url) webButton.href=data.web_url;
  }catch(e){ webButton.hidden=true; infoPop.textContent='Información de la página no disponible.'; }
}
function markExternalLinks(){
  try{
    for(const a of c.contentDocument.querySelectorAll('a[href]')){
      const u=new URL(a.href,location.href);
      if((u.protocol==='http:'||u.protocol==='https:')&&u.origin!==location.origin){
        a.target='_blank'; a.rel='noopener noreferrer';
        if(!a.title) a.title='Requiere conexión';
      }
    }
  }catch(e){}
}
c.addEventListener('load',()=>{
  try{
    const l=c.contentWindow.location, p=l.pathname+l.search;
    history.replaceState(null,'',p==='/home'?'#':'#'+encodeURI(p));
    document.title=c.contentDocument.title||document.title;
    markExternalLinks();
    updatePageTools();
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
infoButton.addEventListener('click',()=>{infoPop.hidden=!infoPop.hidden;infoButton.setAttribute('aria-expanded',String(!infoPop.hidden));});
document.addEventListener('click',e=>{if(!infoPop.contains(e.target)&&e.target!==infoButton){infoPop.hidden=true;infoButton.setAttribute('aria-expanded','false');}});
fromHash();
</script></body></html>"""


class _ViewerHTTPServer(ThreadingHTTPServer):
    """Servidor que drena solicitudes y libera explícitamente el archivo ZIM al cerrarse."""

    daemon_threads = False

    def __init__(self, address: tuple[str, int], content: ZimContent):
        self.content: ZimContent | None = content
        super().__init__(address, make_handler(content))

    def release_content(self) -> None:
        """Suelta el handler que conserva `libzim.Archive` después de cerrar el socket."""
        self.RequestHandlerClass = BaseHTTPRequestHandler
        self.content = None
        # libzim no expone Archive.close(); recolectar sus ciclos libera el handle Win32.
        gc.collect()


def make_handler(content: ZimContent | object):
    source_path = getattr(
        content, "zim_path", getattr(getattr(content, "store", None), "database", Path("Wikipedia"))
    )
    title = content.metadata("Title", Path(source_path).stem)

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
                self._search(params.get("q", [""])[0], params.get("page", ["1"])[0])
            elif route == "/api/suggest":
                self._suggest(params.get("q", [""])[0])
            elif route == "/api/page-info":
                self._page_info(params.get("route", [""])[0])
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
            body += (
                f'<form class="home-search" action="/search" method="get">'
                f'<label for="home-query">Buscar en {html.escape(title)}</label>'
                '<div><input id="home-query" name="q" type="search" autocomplete="off" autofocus>'
                '<button type="submit">Buscar</button></div></form>'
            )
            self._send(HTTPStatus.OK, _page(title, body))

        def _wiki(self, path: str):
            entry = content.find(path)
            if entry is None:
                return self._not_found(f"«{path}» no está en este archivo.")
            if entry.path != path:  # redirección o prefijo antiguo: ir a la ruta canónica
                return self._redirect(_wiki_url(entry.path))
            data, mimetype = content.read(entry)
            if mimetype == "text/html":
                data = _inject_external_link_hint(data)
            ctype = f"{mimetype}; charset=utf-8" if mimetype.startswith("text/") else mimetype
            self._send(HTTPStatus.OK, data, ctype, cache="public, max-age=86400")

        def _suggest(self, query: str):
            data = [{"title": t, "url": _wiki_url(p)} for p, t in content.suggest(query)]
            self._send(HTTPStatus.OK, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _page_info(self, route: str):
            path = None
            if route == "/home":
                path = content.main_path()
            elif route.startswith("/wiki/"):
                path = urllib.parse.unquote(route[len("/wiki/"):])
            data = content.page_info(path)
            self._send(HTTPStatus.OK, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _search(self, query: str, page_value: str = "1"):
            query = query.strip()
            try:
                page = max(1, int(page_value))
            except ValueError:
                page = 1
            title_offset = (page - 1) * 10
            text_offset = (page - 1) * 20
            body = f"<h1>Buscar</h1><p>Consulta: <b>{html.escape(query)}</b></p>"
            has_next = False
            if query:
                titles, title_has_next = content.suggest_page(query, title_offset, 10)
                has_next |= title_has_next
                body += "<h2>Coincidencias por título</h2>"
                body += "<ul>" + "".join(f'<li><a href="{_wiki_url(p)}">{html.escape(t)}</a></li>' for p, t in titles) + "</ul>" if titles else "<p class='muted'>Sin coincidencias.</p>"
                if content.has_fulltext_index:
                    seen = {p for p, _ in titles}
                    texts, text_has_next = content.fulltext_page(query, text_offset, 20)
                    has_next |= text_has_next
                    texts = [(p, t) for p, t in texts if p not in seen]
                    body += "<h2>En el texto</h2>"
                    body += "<ul>" + "".join(f'<li><a href="{_wiki_url(p)}">{html.escape(t)}</a></li>' for p, t in texts) + "</ul>" if texts else "<p class='muted'>Sin resultados.</p>"
                else:
                    body += "<p class='muted'>Este archivo no incluye índice de texto completo.</p>"
                if page > 1 or has_next:
                    body += '<nav class="pagination" aria-label="Paginación">'
                    if page > 1:
                        previous = "/search?" + urllib.parse.urlencode({"q": query, "page": page - 1})
                        body += f'<a rel="prev" href="{html.escape(previous, quote=True)}">Anterior</a> '
                    body += f"<span>Página {page}</span>"
                    if has_next:
                        following = "/search?" + urllib.parse.urlencode({"q": query, "page": page + 1})
                        body += f' <a rel="next" href="{html.escape(following, quote=True)}">Siguiente</a>'
                    body += "</nav>"
            self._send(HTTPStatus.OK, _page("Buscar", body))

    return Handler


def create_server(zim_path: Path, host: str = "127.0.0.1", port: int = 8080) -> ThreadingHTTPServer:
    zim_path = Path(zim_path)
    if zim_path.suffix.lower() != ".zim":
        raise ValueError("La versión 0.1 solo puede servir archivos ZIM.")
    content = ZimContent(zim_path)
    return _ViewerHTTPServer((host, port), content)


def serve_forever(
    zim_path: Path, host: str = "127.0.0.1", port: int = 8080, open_browser: bool = False
) -> None:
    httpd = create_server(zim_path, host, port)
    shown = "localhost" if host in ("127.0.0.1", "0.0.0.0") else host
    url = f"http://{shown}:{httpd.server_address[1]}/"
    print(f"Sirviendo {zim_path.name} en {url}  (Ctrl+C para parar)")
    if open_browser and not _open_browser(url):
        print(f"No se pudo abrir el navegador. Abre esta dirección: {url}", file=sys.stderr)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nParado.")
    finally:
        httpd.server_close()
