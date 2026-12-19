# Instrucciones para agentes de IA

Proyecto: **download-wikipedia**, una herramienta de terminal (Linux/WSL) que descarga la
Wikipedia de un idioma, sin imágenes, a `WIKIPEDIA_<IDIOMA>` y la sirve en `localhost`. La versión
0.1 está publicada; la 0.2 planifica una interfaz de escritorio con Tkinter para Linux y Windows.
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

## Estado y aspectos por verificar

- El visor ya se probó con ZIM reales `simple mini` y `es nopic`; ver resultados en `docs/WORKLOG.md`.
- La interfaz Tkinter de 0.2 debe verificarse en Windows además de Linux, incluyendo instalación de
  `libzim`, disponibilidad de Tk y empaquetado nativo de escritorio.
- El backend `crawl` está en el árbol como trabajo aplazado; no se ofrece en la versión 0.1. Antes de
  reintroducirlo en CLI o GUI, validar con contenido real, reanudación y el visor.

## Flujo de trabajo sugerido

1. Elige una tarea de `docs/ROADMAP.md`, y márcala al terminar.
2. Escribe primero el test, luego la implementación.
3. Ejecuta `pytest` y `download-wikipedia doctor`.
4. Commits pequeños con mensaje en español en imperativo.
