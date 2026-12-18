# download-wikipedia

[![Pruebas](https://github.com/ualfrg982/download-wikipedia/actions/workflows/tests.yml/badge.svg)](https://github.com/ualfrg982/download-wikipedia/actions/workflows/tests.yml)

Descarga la Wikipedia de **un idioma** (sin imágenes) a una carpeta `WIKIPEDIA_<IDIOMA>` y
la consulta **sin conexión** en `http://localhost` desde el navegador, con búsqueda y enlaces
internos funcionando. Pensado para terminal de Linux o WSL.

> Estado: versión 0.1 en preparación. Las pruebas automatizadas usan un espejo HTTP local y un ZIM
> sintético; el visor también se validó visualmente con `simple mini` y se midió con `es nopic` real
> en Debian/WSL2. Consulta resultados y pendientes en `docs/ROADMAP.md` y `docs/WORKLOG.md`.

## Guía rápida

Desde la raíz del repositorio, prepara el entorno una vez:

```bash
./scripts/setup.sh
source .venv/bin/activate
download-wikipedia doctor
```

Consulta primero el tamaño, descarga un idioma y abre el visor:

```bash
download-wikipedia info --lang es
download-wikipedia download --lang es --dest ~/wikis
download-wikipedia serve ~/wikis/WIKIPEDIA_ES --open
```

Para probar con una edición más pequeña, usa `--lang simple --flavor mini`. El visor muestra la fecha
de la copia ZIM y permite abrir la página actual en Wikipedia cuando hay conexión.

## Captura

![Visor local con la Wikipedia Simple English mini](docs/images/visor-simple.png)

## Cómo funciona

1. Descarga el archivo **ZIM** de la Wikipedia (HTML ya renderizado y comprimido, sin imágenes)
   desde `download.kiwix.org`. **No hace falta instalar Kiwix**: el ZIM es solo un archivo.
2. Lo lee con [`libzim`](https://pypi.org/project/libzim/) (librería de Python, se instala con `pip`)
   y lo sirve con un servidor propio en `127.0.0.1`.

Decisiones del proyecto: ver `docs/DESIGN.md`. La propuesta para la futura interfaz de escritorio
está en [`docs/INTERFAZ-USUARIO.md`](docs/INTERFAZ-USUARIO.md).

## Instalación (WSL / Linux)

Requiere **Python ≥ 3.11** (lo exige `libzim`). Ubuntu 24.04 lo trae; en Ubuntu 22.04 (Python 3.10)
instala uno más reciente, por ejemplo con `uv` o `deadsnakes`.

```bash
git clone <url-del-repo> download-wikipedia && cd download-wikipedia
./scripts/setup.sh            # crea .venv e instala el paquete con las dependencias de desarrollo
source .venv/bin/activate
download-wikipedia doctor     # comprueba Python, libzim y espacio libre
```

También se puede instalar el checkout con `pipx`, que crea un entorno aislado para el comando:

```bash
pipx install .
download-wikipedia doctor
```

## Uso

```bash
# Ver qué edición y tamaño hay para un idioma (no descarga)
download-wikipedia info --lang es

# Descargar (crea ./WIKIPEDIA_ES). Reanuda si se interrumpe: basta repetir el comando.
download-wikipedia download --lang es --dest ~/wikis

# Alternativa experimental basada en la API (HTML en SQLite; puede tardar mucho)
download-wikipedia download --lang es --mode crawl --dest ~/wikis

# Limitar crawl a una categoría y sus subcategorías directas (profundidad 1)
download-wikipedia download --lang es --mode crawl --category "Física" --dest ~/wikis

# Varias categorías y solo sus artículos directos (profundidad 0)
download-wikipedia download --lang es --mode crawl --category "Física" \
  --category "Historia" --depth 0 --dest ~/wikis

# Probar rápido con algo pequeño
download-wikipedia download --lang simple --flavor mini --dest ~/wikis --dry-run

# Consultar sin conexión: abre http://localhost:8080 en el navegador de Windows o Linux
download-wikipedia serve ~/wikis/WIKIPEDIA_ES

# Abrir el visor automáticamente en una pestaña del navegador
download-wikipedia serve ~/wikis/WIKIPEDIA_ES --open

# Comprobar si hay una edición más reciente y descargarla
download-wikipedia update ~/wikis/WIKIPEDIA_ES

# El backend crawl también se sirve desde su base SQLite
download-wikipedia serve ~/wikis/WIKIPEDIA_ES
```

El modo `crawl` enumera las páginas del idioma y descarga su HTML renderizado una por una. Guarda
el avance en `crawl.sqlite3`; al repetir el comando continúa lo pendiente y reintenta los errores.
`--category` se puede repetir para limitar el contenido a categorías; `--depth 0` incluye solo sus
artículos directos, `--depth 1` añade subcategorías directas y cada nivel adicional profundiza un
nivel más. El valor predeterminado es 1 cuando se indica una categoría. Si no se indican categorías,
se conserva la enumeración completa. La selección y profundidad deben coincidir al reanudar una base.
`--dry-run` muestra el destino sin crear archivos ni consultar Wikipedia.

La barra del visor incluye un botón de información con la fecha de la copia ZIM y otro para abrir
el artículo actual en Wikipedia. Los ZIM no incluyen la fecha de revisión individual de cada página.

Opciones útiles de `download`: `--flavor nopic|mini`, `--max-size-gb 100`, `--dry-run`, `--yes`.
`update` conserva la edición anterior y cambia el manifiesto solo cuando la descarga nueva termina.

**Consejo WSL:** guarda los datos en el sistema de archivos de Linux (`~/wikis`), no en
`/mnt/c/...`: es mucho más rápido.

Identifícate ante los servidores definiendo `DOWNLOAD_WIKIPEDIA_CONTACT` (tu email o la URL del repo):

```bash
export DOWNLOAD_WIKIPEDIA_CONTACT="tu-email@ejemplo.com"
```

## Estructura

```
src/download_wikipedia/
  cli.py          subcomandos: download, serve, info, update, get, doctor
  naming.py       validación de idioma y nombre WIKIPEDIA_XX
  fetch.py        HTTP: reintentos, descarga con reanudación, SHA-256
  manifest.py     manifest.json de cada carpeta descargada
  server.py       visor local (libzim + http.server)
  sources/zim.py  backend por defecto: descarga del ZIM
  sources/crawl.py  enumeración y descarga reanudable mediante la API
  sources/sqlite_store.py  almacenamiento y lectura del modo crawl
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

El código de este proyecto se distribuye bajo la [licencia MIT](LICENSE). El contenido de Wikipedia
tiene su propia licencia (habitualmente CC BY-SA 4.0); si redistribuyes datos, conserva la atribución
y comprueba la licencia concreta del contenido utilizado.
