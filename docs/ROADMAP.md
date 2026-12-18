# Hoja de ruta

Marca `[x]` al completar. Criterios de aceptación entre paréntesis.

## Hecho

- [x] Estructura del proyecto, CLI (`download`, `serve`, `info`, `get`, `doctor`), tests sin red.
- [x] Nombre de salida `WIKIPEDIA_<IDIOMA>`, validación de idioma, `manifest.json`.
- [x] Descarga con reanudación, reintentos, comprobación de espacio, límite de 100 GB, SHA-256.
- [x] Visor local con barra de búsqueda, autocompletado, redirecciones y 404 (probado con ZIM sintético).

## Fase 2 — Validar con un ZIM real (PRIORIDAD)

- [x] `download-wikipedia info --lang simple --flavor mini|nopic` y
      `download-wikipedia info --lang es --flavor mini` funcionan contra `download.kiwix.org`.
      Confirmado el patrón `wikipedia_en-simple_all_<variante>_AAAA-MM.zim`; el alias de idioma se
      corrigió. El 17-12-2026 el catálogo mostró `simple` 2026-09 (mini 0,5 GB; nopic 1,0 GB) y
      `es` 2026-10 (mini 3,8 GB). La descarga `simple mini` 2026-09 se completó y el manifiesto
      confirma SHA-256; no se verificó la disponibilidad de sumas para las otras ediciones.
- [x] Descargar una edición pequeña (`--lang simple --flavor mini`) y abrirla con `serve`.
      (Portada, un artículo, CSS aplicado, enlaces internos, búsqueda por título y de texto.)
      Validación HTTP completada con la edición 2026-09: portada y artículos responden, las hojas
      CSS y enlaces internos relativos se sirven, las redirecciones funcionan y hay resultados de
      título y texto. El usuario confirmó en navegador que estilos, enlaces y búsqueda funcionan.
- [x] Probar un artículo con plantillas/infobox y uno con fórmulas. Anotar qué falta sin imágenes.
      En `Earth` se encontró el infobox; `Euler's_formula` incluye MathML y SVG de fórmula que el
      servidor entrega correctamente. Las fotografías del artículo se sustituyen por marcadores
      SVG; no se hizo una revisión visual en navegador.
- [ ] Probar `nopic` de un idioma mediano. Medir RAM, tiempo de arranque y latencia de búsqueda.
      `es nopic` 2026-10 pesa 12,4 GB. La descarga está en curso; después habrá que medir RAM,
      tiempo de arranque y latencia de búsqueda. Medición preliminar de `simple mini` disponible
      en `WORKLOG.md`; no sustituye esta prueba.
- [x] Interrumpir una descarga con Ctrl+C y reanudarla.
      El parcial de `simple mini` se conservó tras Ctrl+C y se completó después con el mismo
      comando; el manifiesto confirma la verificación SHA-256.
- [x] Probar el visor en WSL con datos en `~/` y comparar con `/mnt/c`.
      El ZIM `simple mini` se sirvió desde ambas rutas; portada y búsqueda respondieron HTTP 200.
      Ver tiempos y memoria comparativos en `WORKLOG.md`.

Estado de las comprobaciones y resumen de trabajo: [`WORKLOG.md`](WORKLOG.md).

## Fase 3 — Pulido del visor

- [x] Resaltar en el visor si un enlace externo requiere conexión.
- [x] Página de portada con artículos aleatorios / cuadro de búsqueda grande.
- [x] Paginación de resultados de búsqueda.
- [x] Opción `serve --open` para abrir el navegador (Explorer en WSL si está disponible).
- [x] Botón de información con la fecha de la copia y botón para abrir la página actual en Wikipedia.
      El ZIM no conserva la fecha individual de revisión; el visor lo aclara y muestra la fecha del archivo.

## Fase 4 — Modo `crawl` (opcional)

- [x] Enumerar títulos con `list=allpages` (paginando con `continue`).
      `sources/crawl.py` ya expone un iterador reanudable por cursor, con límite de lote y un
      límite opcional de títulos para pruebas parciales. Validado con la API española en 3 llamadas.
- [x] Enumerar títulos con estado y cursor reanudable en SQLite.
      Cada lote y el cursor siguiente se guardan en la misma transacción.
- [ ] Añadir selección de páginas por categorías y profundidad.
- [x] Almacén SQLite con HTML comprimido y búsqueda paginada por título.
- [x] Servir el almacén SQLite desde `server.py` con la misma interfaz del visor ZIM.
- [x] Descargar páginas HTML enumeradas y actualizar su estado/progreso en SQLite.
      `download --mode crawl` guarda éxitos y fallos en `crawl.sqlite3`, muestra progreso,
      reanuda pendientes/reintenta errores y se detiene ante fallos de transporte o `maxlag`.

## Fase 5 — Release 0.1

- [x] Completar README de usuario e incluir una captura real del visor.
- [x] Licencia MIT añadida en `LICENSE`, con titular alineado al usuario del repositorio.
- [x] CI de GitHub Actions con `pytest` para Python 3.11 y 3.13.
- [x] Instalar con `pipx` desde el checkout en Debian 13/WSL2.
- [ ] Comprobar la instalación en Ubuntu 22.04/24.04 bajo WSL.
- [x] Subcomando `update`: comparar `manifest.json` con la última edición disponible y descargar
      la nueva sin borrar la edición anterior; el manifiesto cambia al completar la descarga.
- [ ] Cerrar tareas pendientes de validación real de fase 2 y los filtros por categoría/profundidad
      del modo crawl, o retirar explícitamente del alcance de 0.1 lo que no se vaya a publicar.
- [ ] Preparar notas de versión y comprobar los artefactos/versionado antes de publicar `0.1.0`.

La interfaz gráfica descrita en `INTERFAZ-USUARIO.md` queda para la versión 0.2; no forma parte
del alcance de la primera release.
