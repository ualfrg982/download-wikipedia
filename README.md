# download-wikipedia

[![Pruebas](https://github.com/ualfrg982/download-wikipedia/actions/workflows/tests.yml/badge.svg)](https://github.com/ualfrg982/download-wikipedia/actions/workflows/tests.yml)

Descarga la Wikipedia de **un idioma** (sin imágenes) a una carpeta `WIKIPEDIA_<IDIOMA>_<VARIANTE>` y
la consulta **sin conexión** en `http://localhost` desde el navegador, con búsqueda y enlaces
internos funcionando. Pensado para terminal de Linux o WSL.

> Estado: versión 0.1 publicada; versión 0.2.0 en preparación. La GUI Tkinter consulta el catálogo,
> descarga en cola, descubre y elimina descargas locales y abre el visor. Antes de publicar faltan
> las pruebas finales en Windows 10 y Ubuntu 22.04/24.04, y generar/verificar los artefactos.
> Windows 11 y Debian 12 quedan fuera de esta versión. Consulta `docs/ROADMAP.md`,
> `docs/INTERFAZ-USUARIO.md` y `docs/WORKLOG.md`.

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
download-wikipedia serve ~/wikis/WIKIPEDIA_ES_nopic --open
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

Decisiones del proyecto: ver `docs/DESIGN.md`. El plan y estado de la interfaz de escritorio están
en [`docs/INTERFAZ-USUARIO.md`](docs/INTERFAZ-USUARIO.md).

## Instalación (WSL / Linux)

Requiere **Python ≥ 3.11** (lo exige `libzim`). Ubuntu 24.04 lo trae; en Ubuntu 22.04 (Python 3.10)
instala uno más reciente, por ejemplo con `uv` o `deadsnakes`.

```bash
git clone <url-del-repo> download-wikipedia && cd download-wikipedia
./scripts/setup.sh            # crea .venv e instala el paquete con las dependencias de desarrollo
source .venv/bin/activate
download-wikipedia doctor     # comprueba Python, libzim y espacio libre
download-wikipedia-gui        # abre el prototipo de escritorio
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

# Descargar (crea ./WIKIPEDIA_ES_nopic). Reanuda si se interrumpe: basta repetir el comando.
download-wikipedia download --lang es --dest ~/wikis

# Probar rápido con algo pequeño
download-wikipedia download --lang simple --flavor mini --dest ~/wikis --dry-run

# Consultar sin conexión: abre http://localhost:8080 en el navegador de Windows o Linux
download-wikipedia serve ~/wikis/WIKIPEDIA_ES_nopic

# Abrir el visor automáticamente en una pestaña del navegador
download-wikipedia serve ~/wikis/WIKIPEDIA_ES_nopic --open

# Comprobar si hay una edición más reciente y descargarla
download-wikipedia update ~/wikis/WIKIPEDIA_ES_nopic

```

La versión 0.1 descarga y sirve archivos ZIM. El backend experimental basado en la API (`crawl`) se
pospone a la versión 0.3 mientras se completa su validación.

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
  cli.py                 comandos de terminal y compatibilidad con 0.1
  gui.py                 ventana Tkinter, tablas, filtros y coordinación de hilos
  config.py              preferencias EN/ES y carpeta local
  library.py             descubrimiento/validación de ZIM y parciales
  local_viewer.py        servidores abiertos desde la GUI
  download_service.py   descarga compartida, progreso y cancelación
  fetch.py               HTTP, reintentos, reanudación CLI y SHA-256
  manifest.py            lectura/escritura de manifest.json
  server.py              visor HTTP local basado en libzim
  naming.py              validación de idioma y nombre WIKIPEDIA_XX
  sources/catalog.py     caché y nombres de idiomas EN/ES
  sources/zim.py         catálogo Kiwix y ediciones disponibles
  sources/crawl.py        backend experimental aplazado
  sources/sqlite_store.py almacén del backend crawl aplazado
tests/                   pruebas, espejo HTTP local y ZIM sintético
docs/                    diseño, hoja de ruta, interfaz, historial y notas de versión
Releases/Release 0.1/   archivos preparados para la publicación manual
scripts/setup.sh        instalación del entorno de desarrollo
scripts/build_gui.py    creación del ejecutable de escritorio de un solo archivo
docs/BUILD-EXECUTABLE.md instrucciones y límites del empaquetado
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
