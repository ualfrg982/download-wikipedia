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
      `es` 2026-10 (mini 3,8 GB). La existencia de sumas publicadas para la edición no quedó
      confirmada; la descarga interrumpida no llegó a la fase de verificación.
- [ ] Descargar una edición pequeña (`--lang simple --flavor mini`) y abrirla con `serve`.
      (Portada, un artículo, CSS aplicado, enlaces internos, búsqueda por título y de texto.)
- [ ] Probar un artículo con plantillas/infobox y uno con fórmulas. Anotar qué falta sin imágenes.
- [ ] Probar `nopic` de un idioma mediano. Medir RAM, tiempo de arranque y latencia de búsqueda.
- [ ] Interrumpir una descarga con Ctrl+C y reanudarla.
- [ ] Probarlo todo en WSL (datos en `~/`, y comparar con `/mnt/c`).

Estado de las comprobaciones y resumen de trabajo: [`WORKLOG.md`](WORKLOG.md).

## Fase 3 — Pulido del visor

- [ ] Resaltar en el visor si un enlace externo requiere conexión.
- [ ] Página de portada con artículos aleatorios / cuadro de búsqueda grande.
- [ ] Paginación de resultados de búsqueda.
- [ ] Opción `--open` para abrir el navegador (cuidado con WSL).

## Fase 4 — Modo `crawl` (opcional)

- [ ] Enumerar títulos con `list=allpages` (paginando con `continue`).
- [ ] Descargar lista de títulos/categoría/profundidad con estado en SQLite y reanudación.
- [ ] Almacén SQLite con HTML comprimido y búsqueda por título.
- [ ] Servir ese almacén desde `server.py` (abstraer el acceso a contenido).

## Fase 5 — Distribución

- [ ] README con capturas, licencia del código, CI (GitHub Actions) con `pytest`.
- [ ] `pipx install .` y comprobación en Ubuntu 22.04/24.04 bajo WSL.
- [ ] Subcomando `update` (comparar `manifest.json` con la última edición disponible).
