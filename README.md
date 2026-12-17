# download-wikipedia

Descarga la Wikipedia de **un idioma** (sin imágenes) a una carpeta `WIKIPEDIA_<IDIOMA>` y
la consulta **sin conexión** en `http://localhost` desde el navegador, con búsqueda y enlaces
internos funcionando. Pensado para terminal de Linux o WSL.

> Estado: versión 0.1 funcional. Descarga, verificación, reanudación y visor local están probados
> con un ZIM sintético y un espejo HTTP local. El catálogo real de Kiwix se ha comprobado para
> `simple` y `es`; la validación del visor con un ZIM real sigue pendiente (ver `docs/ROADMAP.md`,
> fase 2 y el resumen en `docs/WORKLOG.md`).

## Cómo funciona

1. Descarga el archivo **ZIM** de la Wikipedia (HTML ya renderizado y comprimido, sin imágenes)
   desde `download.kiwix.org`. **No hace falta instalar Kiwix**: el ZIM es solo un archivo.
2. Lo lee con [`libzim`](https://pypi.org/project/libzim/) (librería de Python, se instala con `pip`)
   y lo sirve con un servidor propio en `127.0.0.1`.

Decisiones del proyecto: ver `docs/DESIGN.md`.

## Instalación (WSL / Linux)

Requiere **Python ≥ 3.11** (lo exige `libzim`). Ubuntu 24.04 lo trae; en Ubuntu 22.04 (Python 3.10)
instala uno más reciente, por ejemplo con `uv` o `deadsnakes`.

```bash
git clone <url-del-repo> download-wikipedia && cd download-wikipedia
./scripts/setup.sh            # crea .venv e instala el paquete con las dependencias de desarrollo
source .venv/bin/activate
download-wikipedia doctor     # comprueba Python, libzim y espacio libre
```

## Uso

```bash
# Ver qué edición y tamaño hay para un idioma (no descarga)
download-wikipedia info --lang es

# Descargar (crea ./WIKIPEDIA_ES). Reanuda si se interrumpe: basta repetir el comando.
download-wikipedia download --lang es --dest ~/wikis

# Probar rápido con algo pequeño
download-wikipedia download --lang simple --flavor mini --dest ~/wikis --dry-run

# Consultar sin conexión: abre http://localhost:8080 en el navegador de Windows o Linux
download-wikipedia serve ~/wikis/WIKIPEDIA_ES
```

Opciones útiles de `download`: `--flavor nopic|mini`, `--max-size-gb 100`, `--dry-run`, `--yes`.

**Consejo WSL:** guarda los datos en el sistema de archivos de Linux (`~/wikis`), no en
`/mnt/c/...`: es mucho más rápido.

Identifícate ante los servidores definiendo `DOWNLOAD_WIKIPEDIA_CONTACT` (tu email o la URL del repo):

```bash
export DOWNLOAD_WIKIPEDIA_CONTACT="tu-email@ejemplo.com"
```

## Estructura

```
src/download_wikipedia/
  cli.py          subcomandos: download, serve, info, get, doctor
  naming.py       validación de idioma y nombre WIKIPEDIA_XX
  fetch.py        HTTP: reintentos, descarga con reanudación, SHA-256
  manifest.py     manifest.json de cada carpeta descargada
  server.py       visor local (libzim + http.server)
  sources/zim.py  backend por defecto: descarga del ZIM
  sources/crawl.py  backend de descargas parciales (pendiente)
tests/            pytest (sin red: usan un espejo HTTP local y un ZIM sintético)
docs/             DESIGN.md, ROADMAP.md, PLAN-inicial.md
AGENTS.md         instrucciones para agentes de IA que trabajen en el repo
```

## Tests

```bash
pytest
```

## Subir a git

```bash
git init -b main
git add .
git commit -m "Esqueleto inicial de download-wikipedia"
git remote add origin <url-del-repo>
git push -u origin main
```

## Licencia y atribución

Pendiente de elegir licencia para el código. El contenido de Wikipedia se publica bajo
CC BY-SA 4.0; si redistribuyes datos, conserva la atribución.
