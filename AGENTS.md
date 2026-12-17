# Instrucciones para agentes de IA

Proyecto: **download-wikipedia**, una herramienta de terminal (Linux/WSL) que descarga la
Wikipedia de un idioma, sin imágenes, a `WIKIPEDIA_<IDIOMA>` y la sirve en `localhost`.
Léelo todo antes de tocar código: `README.md`, `docs/DESIGN.md` y `docs/ROADMAP.md`.

## Decisiones cerradas (no las cambies sin preguntar)

- Python ≥ 3.11. Preferir librería estándar; la única dependencia de ejecución es `libzim`.
- **Sin imágenes.** Variantes permitidas: `nopic` (por defecto) y `mini`. Nunca `maxi`.
- **Un idioma por ejecución**, elegido con `--lang`. Salida: carpeta `WIKIPEDIA_<IDIOMA>` (en mayúsculas).
- Tamaño máximo de una descarga: 100 GB (`--max-size-gb`).
- Visor: servidor local + navegador (sin Kiwix, sin Electron). Escucha en `127.0.0.1` por defecto.
- **No depender de la aplicación Kiwix** (el usuario no consiguió usarla). Descargar el `.zim` es
  válido; leerlo con `libzim` también.
- El comando se llama `download-wikipedia`.

## Convenciones

- Identificadores y nombres de archivo en inglés; mensajes al usuario, docstrings, comentarios y docs en español.
- Tipado con `from __future__ import annotations`. Funciones pequeñas y testeables.
- Mensajes de error accionables; códigos de salida: 0 correcto, 1 error, 2 uso incorrecto (argparse).
- Respeta a los servidores: `User-Agent` identificable (`DOWNLOAD_WIKIPEDIA_CONTACT`), reintentos con
  espera, respetar `Retry-After`/429, pocas peticiones simultáneas.
- Los `.zim`, `.part` y las carpetas `WIKIPEDIA_*` **nunca** se commitean (ver `.gitignore`).

## Pruebas

- `pytest` debe pasar siempre y **no debe usar internet**: hay un espejo HTTP local y un ZIM
  sintético en `tests/conftest.py`.
- Todo cambio de comportamiento lleva su test. Las pruebas con ZIM reales y red son manuales
  (se documentan en `docs/ROADMAP.md`).

## Qué NO está verificado todavía

- El servidor se ha probado solo con un ZIM sintético. Con un ZIM real de Wikipedia hay que
  comprobar: rutas de los artículos, CSS/JS (`_mw_/...`), enlaces relativos, redirecciones,
  búsqueda y rendimiento. Empieza por la fase 2 de `docs/ROADMAP.md`.
- El nombre exacto de los archivos y los `.sha256` en `download.kiwix.org` se asumió por la
  convención `wikipedia_<idioma>_all_<variante>_<AAAA-MM>.zim`: confírmalo con `info`/`--dry-run`.

## Flujo de trabajo sugerido

1. Elige una tarea de `docs/ROADMAP.md`, y márcala al terminar.
2. Escribe primero el test, luego la implementación.
3. Ejecuta `pytest` y `download-wikipedia doctor`.
4. Commits pequeños con mensaje en español en imperativo.
