# download-wikipedia

[![Pruebas](https://github.com/ualfrg982/download-wikipedia/actions/workflows/tests.yml/badge.svg)](https://github.com/ualfrg982/download-wikipedia/actions/workflows/tests.yml)

Aplicación para descargar una edición de Wikipedia y consultarla sin conexión. La versión 0.2.0
incluye una interfaz de escritorio en inglés y español, además de la herramienta de terminal.

## Descargar

La release incluye un ejecutable autónomo por plataforma. Descarga el archivo correspondiente desde
[GitHub Releases](https://github.com/ualfrg982/download-wikipedia/releases/tag/v0.2.0):

- **Windows 10 x86_64:** `download-wikipedia-windows-x86_64.exe`
- **Linux x86_64:** `download-wikipedia-linux-x86_64`, construido en Ubuntu 22.04 para Ubuntu
  22.04/24.04. Debian 13/WSL cuenta con validación manual previa.

No hace falta instalar Python para ejecutar estos archivos. En Linux, si hiciera falta, concede
permiso de ejecución con `chmod +x download-wikipedia-linux-x86_64` y ábrelo desde el escritorio o
la terminal. Windows 11 y Debian 12 no forman parte del alcance de compatibilidad declarado para
esta release.

## Uso de la aplicación

Al iniciar, la pestaña **Intro** permite elegir el idioma de la interfaz y la carpeta de descargas.
En **Wikipedias** se consulta el catálogo disponible, se filtra por variante (`nopic` o `mini`) y se
inician descargas. La aplicación procesa una descarga a la vez y coloca las demás en una cola FIFO.
Se puede cancelar una descarga activa o pendiente.

La pestaña **Descargadas** encuentra ediciones completas, parciales y archivos ZIM sueltos bajo la
carpeta elegida. Desde ahí se abre el visor en el navegador o se eliminan elementos seleccionados.
Al borrar una edición, solo se quitan sus archivos; la carpeta de descargas nunca se elimina.
Cancelar una descarga limpia el archivo parcial y su carpeta de edición si queda vacía.

El visor funciona en el navegador mediante un servidor local. Los archivos ZIM no incluyen
imágenes; no hace falta instalar Kiwix. La GUI no reanuda descargas parciales tras cerrar la
aplicación y descarta la cola pendiente al salir.

![Ventana de download-wikipedia 0.2.0](Releases/Release%200.2/dw-screenshot.png)

## Funcionamiento

1. La aplicación consulta el catálogo de Kiwix y descarga el ZIM elegido desde `download.kiwix.org`.
2. `libzim` lee el archivo ZIM y el servidor local entrega sus páginas al navegador en
   `127.0.0.1`, con búsqueda y enlaces internos.

Las variantes disponibles son `nopic` (artículos completos sin imágenes) y `mini` (ediciones
reducidas). Cada descarga es de un idioma. La implementación experimental de `crawl` no se expone
en esta versión; su validación completa está prevista para 0.3.

## Uso desde terminal

La CLI sigue disponible para Linux/WSL y requiere Python 3.11 o posterior y `libzim`:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
download-wikipedia doctor
download-wikipedia info --lang es
download-wikipedia download --lang es --dest ~/wikis
download-wikipedia serve ~/wikis/WIKIPEDIA_ES_nopic --open
```

También se puede usar `--lang simple --flavor mini` para una edición menor o `update` para buscar
una edición más reciente. La CLI conserva la reanudación de descargas interrumpidas. Consulta
`download-wikipedia --help` y `download-wikipedia <comando> --help` para ver las opciones.

## Desarrollo

Se requiere Python 3.11 o posterior. Para preparar el entorno de desarrollo y ejecutar la suite:

```bash
./scripts/setup.sh
source .venv/bin/activate
pytest
```

La documentación del diseño, la interfaz y el empaquetado está en `docs/`. La hoja de ruta de
próximas versiones está en [`docs/ROADMAP.md`](docs/ROADMAP.md).

## Licencia y atribución

El código del proyecto se distribuye bajo la [licencia MIT](LICENSE). El contenido de Wikipedia
conserva sus propias licencias y condiciones de atribución (habitualmente CC BY-SA 4.0); consúltalas
antes de redistribuir contenido descargado.
