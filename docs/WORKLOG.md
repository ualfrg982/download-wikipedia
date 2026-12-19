# Resumen de trabajo

## 18 de diciembre de 2026 — Inicio de preparación de release 0.1

- Se creó `.github/workflows/tests.yml`: GitHub Actions ejecutará `pytest` con Python 3.11 y 3.13
  en cada push, pull request o ejecución manual. El workflow solo solicita permiso de lectura del
  repositorio y no conserva las credenciales de checkout.
- README actualizado con insignia de CI, instalación del checkout mediante `pipx`, una captura del
  visor y la información de licencia MIT elegida por el usuario.
- El entorno de trabajo es Debian 13 sobre WSL2. La comprobación de `pipx` no representa todavía la
  instalación exigida en Ubuntu 22.04/24.04.
- `PIPX_HOME=/tmp/download-wikipedia-pipx-home pipx install .` instaló la versión 0.1.0 en Python
  3.13.5; el ejecutable reportó la versión y `doctor` detectó `libzim` 4.1.0 correctamente. Se usó
  un directorio temporal para no cambiar la instalación global del usuario.
- Se añadió `download-wikipedia update WIKIPEDIA_XX`: compara la edición del manifiesto con el
  catálogo, admite `--dry-run`, límite de tamaño y confirmación; conserva el ZIM anterior y escribe
  el manifiesto nuevo solo tras terminar la descarga. Pruebas contra el espejo HTTP local cubren
  actualización, modo de prueba, sin cambios y manifiesto ausente (`4 passed`).
- Se reconstruyó el entorno temporal de `pipx` después de añadir `update`; la ayuda del ejecutable
  instalado enumera el nuevo subcomando.
- Verificación tras CI, `pipx` y `update`: `67 passed`, `download-wikipedia doctor` pasó y
  `git diff --check` terminó sin errores.
- El usuario eligió MIT. Se añadió `LICENSE` con `ualfrg982`, titular asociado al repositorio, y se
  actualizó la sección de licencia/atribución del README para distinguir el código del contenido
  de Wikipedia. `pyproject.toml` declara SPDX `MIT` y empaqueta el archivo de licencia con la
  configuración PEP 639 de setuptools 77 o posterior ([guía de setuptools](https://setuptools.pypa.io/en/latest/userguide/license_migration.html)).
- El usuario aportó `docs/images/visor-simple.png`; se incorporó al README como captura del visor.
- El usuario sustituyó la captura por una página sin el texto de plantilla sin procesar; README apunta
  a la versión revisada.
- El wheel temporal generado por `pipx` informa `License-Expression: MIT` e incluye `LICENSE` como
  `License-File`. La suite final volvió a pasar: `67 passed`; `doctor` y `git diff --check` pasaron.
- La descarga `es nopic` 2026-10 terminó en `WIKIPEDIA_ES/`; `manifest.json` registra
  `sha256_verified: true`, edición 2026-10 y 13.298.215.428 bytes. `doctor` pasó con Python 3.13.5 y
  `libzim` 4.1.0.
- Smoke test manual del visor con el ZIM real: `create_server` arrancó en 0,52 s; RSS 81,8 MB al
  abrir el archivo y unos 155 MB tras las peticiones. Medianas de 3 GET: `/home` 1,2 ms,
  `/wiki/Madrid` 10,8 ms, sugerencias de título 113,6 ms y búsqueda de texto `España` 328,8 ms.
  El artículo respondió 1.010.429 bytes. El ensayo fue en el sistema de archivos Linux de WSL2;
  no se comparó con `/mnt/c` para este ZIM grande.
- El usuario confirmó verde la ejecución inicial de GitHub Actions. Como el WSL disponible es Debian
  13 y Docker no está integrado, se amplió localmente el workflow a Ubuntu 22.04/24.04 × Python
  3.11/3.13 y se añadió una comprobación `pipx install .` + `doctor`; falta subir y confirmar esta
  nueva matriz.

## 17 de diciembre de 2026

- Se preparó el entorno virtual local con Python 3.13.5 y se instaló el proyecto con sus
  dependencias de desarrollo: `libzim` 4.1.0 y `pytest` 9.2.0.
- `download-wikipedia doctor` terminó correctamente.
- La suite pasó: `37 passed`. Se ejecutó con acceso a sockets locales para permitir el espejo HTTP
  de pruebas; las pruebas no consultan internet.
- La consulta real al catálogo Kiwix confirmó las ediciones `simple` y `es`. Se encontró que
  Simple English se publica como `en-simple`, no como `en_simple`. Se corrigió el alias en
  `naming.py` y se actualizaron las pruebas de nombres y descubrimiento de ZIM.
- Consultas observadas: Simple English mini 2026-09 (0,5 GB), Simple English nopic 2026-09
  (1,0 GB) y español mini 2026-10 (3,8 GB). Los tamaños pueden cambiar cuando se publiquen nuevas
  ediciones.
- Se inició la descarga de Simple English mini para probar el ZIM real. La transferencia avanzó
  hasta unos 122 MB de 506 MB y se detuvo por su velocidad baja (aprox. 0,4 MB/s). Quedó un `.part`
  reanudable en `/tmp/download-wikipedia-validation/WIKIPEDIA_SIMPLE`; por eso todavía no se ha
  verificado su SHA-256 ni probado con `libzim` y el visor. El archivo temporal puede no estar
  disponible en otra máquina o sesión.
- `git diff --check` terminó sin errores. No se marcaron como completadas las comprobaciones que
  requieren abrir una edición ZIM real, probar búsqueda y enlaces en el visor, medir rendimiento o
  usar WSL.

Para continuar en el mismo entorno mientras exista el parcial, activa `.venv` y repite:

```bash
download-wikipedia download --lang simple --flavor mini \
  --dest /tmp/download-wikipedia-validation --yes
```

La descarga retoma el archivo `.part`. Al terminar, continúa con las pruebas manuales de la fase 2
de [`ROADMAP.md`](ROADMAP.md).

## 17 de diciembre de 2026 — Validación HTTP del ZIM real

- Se reanudó y completó `/tmp/download-wikipedia-validation/WIKIPEDIA_SIMPLE/` con
  `wikipedia_en-simple_all_mini_2026-09.zim` (530.482.005 bytes). El manifiesto indica
  `sha256_verified: true`; `download-wikipedia doctor` también pasó.
- `libzim` abre el archivo: título `Wikipedia in simple English`, edición `2026-09`, entrada
  principal `Wikipedia:Offline` e índice de texto completo disponible.
- Con el servidor ligado temporalmente a `127.0.0.1`, `/`, `/home`, `/wiki/Earth`, sugerencias y
  búsqueda respondieron HTTP 200. La búsqueda de `Earth` devolvió coincidencias de título y texto.
  Una hoja CSS de `Earth` respondió como `text/css`; el enlace relativo `The_Blue_Marble` resolvió
  a otro artículo y `USA` redirigió a `United_States`.
- `Earth` contiene un infobox. `Euler's_formula` contiene MathML y referencias a SVG de fórmulas;
  se confirmó que un SVG se sirve como `image/svg+xml`. Las imágenes fotográficas de `Earth` están
  representadas por marcadores SVG, acorde con la edición sin imágenes.
- No hay navegador gráfico ni Playwright/Selenium instalado en este entorno. Por tanto, la entrega
  HTTP de estilos y recursos está verificada, pero no su aplicación visual. La revisión visual y las
  pruebas de rendimiento, `nopic` mediano y WSL siguen pendientes.

## Medición preliminar y reanudación

- La descarga real de `simple mini` se interrumpió con Ctrl+C dejando el `.part`; al repetir el
  comando, se reanudó desde el parcial y terminó con SHA-256 verificado. Se marca esa tarea de fase 2
  como completada.
- En `simple mini` (530.482.005 bytes), `create_server` tardó 0,078 s en abrir el ZIM y escuchar;
  el proceso midió 38,6 MiB de RSS antes de buscar y 99,5 MiB después. Siete peticiones
  `/search?q=Earth` dieron 38,0–86,0 ms (mediana 42,4 ms; máximo observado 86,0 ms).
- Es una medición de referencia en un proceso Python 3.13.5 y un ZIM `mini`; no representa el
  arranque de CLI completo ni satisface la prueba de `nopic` de un idioma mediano. La carga de
  búsquedas elevó el RSS durante el ensayo; no se midió memoria tras liberar cachés o reiniciar.

## Validación WSL: ext4 frente a `/mnt/c`

- Confirmado WSL2 en `i330`; `/home` usa ext4 y `/mnt/c` usa 9p. Se probó el mismo ZIM
  `simple mini` (530.482.005 bytes) desde `~/src/download-wikipedia/WIKIPEDIA_SIMPLE` y desde
  `/mnt/c/Users/Fran/download-wikipedia-validation`.
- El subcomando `serve` arrancó desde las dos rutas; `/` y `/search?q=Earth` respondieron HTTP 200.
- Medición en procesos independientes: apertura y escucha en 0,027 s para ext4 y 0,401 s para 9p;
  RSS tras buscar: 99,3 MiB y 99,4 MiB. Mediana de siete búsquedas: 41,1 ms en ext4 y 143,4 ms
  en 9p (máximos observados: 84,4 y 243,1 ms). Para estos datos, `/mnt/c` fue unas 3,5 veces más
  lento en búsqueda; se recomienda guardar los ZIM en el sistema de archivos Linux.
- `download-wikipedia info --lang es --flavor nopic` encontró la edición 2026-10 de 12,4 GB.
  No se inició: al ritmo de la descarga anterior, requeriría muchas horas. La validación pendiente
  de `nopic` mediano necesitará una red más rápida.
- El usuario comprobó el visor en navegador y confirmó que estilos, enlaces y búsqueda funcionan;
  queda cerrada la validación visual de `simple mini`.

## Fase 3 — Indicador externo y portada con búsqueda

- Las páginas HTML servidas desde el ZIM reciben una regla CSS que añade `↗ requiere conexión` a
  enlaces HTTP(S). Los recursos que no son HTML se sirven sin modificación.
- La portada ahora conserva el enlace a un artículo aleatorio y ofrece un formulario de búsqueda
  grande que envía la consulta a los resultados existentes.
- Se añadieron pruebas para el indicador y el formulario. La suite terminó con `39 passed`,
  `download-wikipedia doctor` pasó y `git diff --check` no detectó errores.
- Smoke test sobre el ZIM real: `/home` mostró el formulario, `/wiki/Earth` recibió el indicador y
  la hoja CSS de Vector siguió respondiendo como `text/css` sin modificaciones.

## Fase 3 — Navegación externa, paginación y apertura del navegador

- Los enlaces HTTP(S) dentro del iframe reciben `target="_blank"` y `rel="noopener noreferrer"`;
  el tachado discreto y el título emergente indican que requieren conexión. Los enlaces locales
  conservan su navegación dentro del visor.
- Los resultados de título y texto admiten `?page=N`, usando offsets de `libzim`; los controles de
  anterior/siguiente se muestran según haya resultados en esa dirección.
- `serve --open` abre una pestaña con `webbrowser` en Linux y usa `explorer.exe` en WSL si existe.
  Si el navegador no se puede abrir, el servidor sigue activo y muestra la dirección para abrirla
  manualmente.
- README y roadmap actualizados. Verificación final: `43 passed`, `download-wikipedia doctor` pasó
  y `git diff --check` terminó sin errores.
- Smoke test adicional con el ZIM real: `/` incluye la lógica de pestaña nueva, `/wiki/Earth`
  recibe el tachado y `/search?q=Earth&page=2` devuelve la segunda página.

## 18 de diciembre de 2026 — Fecha de copia y enlace a Wikipedia

- La barra superior incorpora `ⓘ` y `🔗` a la derecha del buscador. El cuadro de información muestra
  el título actual y la fecha del ZIM; explica que el archivo no incluye la fecha individual de
  revisión de cada artículo.
- El botón de enlace se habilita para páginas HTML y construye su URL pública con el metadato
  `Source` del ZIM y la ruta canónica del artículo. Usa HTTPS, abre otra pestaña y queda oculto para
  búsqueda y recursos internos.
- Se añadieron pruebas del orden de los botones y de la fecha/URL pública de un artículo. La suite
  terminó con `44 passed`, `download-wikipedia doctor` pasó y `git diff --check` terminó sin errores.
- Smoke test con el ZIM real: para `Earth`, el API devuelve fecha `2026-09-27` y URL
  `https://simple.wikipedia.org/wiki/Earth`.

## 18 de diciembre de 2026 — Fase 4: enumeración de títulos

- `sources/crawl.py` ofrece `all_pages(lang)`, un generador que solicita el espacio principal,
  excluye redirecciones y sigue todos los campos del cursor `continue`. Limita el lote a 500
  (máximo anónimo de la API) y permite detenerse tras `limit` títulos. Usa `fetch.http_get`, que
  identifica el cliente y reintenta ante 429/503.
- Las pruebas locales cubren continuación completa en varios lotes, el dominio `simple.wikipedia.org`,
  límite de salida, errores de API, respuestas mal formadas, cursor repetido y límites de lote:
  `9 passed`. Las pruebas no usan internet.
- Smoke test manual en `es.wikipedia.org`: 3 peticiones secuenciales con lotes de 2 devolvieron
  5 títulos y siguieron el cursor real. La documentación oficial confirma el uso de `apcontinue` y
  que se deben reenviar los campos de `continue` ([Allpages](https://www.mediawiki.org/wiki/API:Allpages),
  [Continue](https://www.mediawiki.org/wiki/API:Continue)); las peticiones siguen la guía de
  [etiqueta de la API](https://www.mediawiki.org/wiki/API:Etiquette).
- En este punto se había implementado la enumeración con checkpoint, pero todavía faltaban la
  descarga de artículos, el progreso global y servir el almacén crawl.
- `enumerate_to_sqlite` guarda cada lote y el cursor siguiente en una transacción. Si la siguiente
  petición falla, conserva el último cursor; al volver a ejecutarse, reanuda desde ahí. La tabla
  `pages` reserva estado, categoría y profundidad para los siguientes pasos. Las pruebas simulan una
  interrupción de red, verifican el cursor guardado y completan la enumeración al reanudar.
- Verificación completa tras estos cambios: `53 passed`, `doctor` pasó y `git diff --check` terminó
  sin errores. Categorías/profundidad y descarga de HTML siguen pendientes.
- Se implementó `CrawlStore`, que guarda HTML comprimido con zlib, migra la tabla existente de
  checkpoints y ofrece búsqueda por título con límite y desplazamiento. `CrawlContent` adapta el
  almacén a la interfaz usada por el servidor; `serve` acepta la base SQLite directamente o busca
  `crawl.sqlite3`/`crawl.sqlite`/`crawl.db` dentro de una carpeta.
- Las pruebas cubren lectura del HTML, paginación de sugerencias y rutas HTTP servidas desde SQLite.
  Verificación actual: `58 passed`, `download-wikipedia doctor` pasó y `git diff --check` terminó
  sin errores. En el siguiente cambio se integrará la descarga HTML reanudable con la CLI.
- `parse_page_html` obtiene HTML renderizado con `action=parse`; la API documenta `prop=text` como el
  HTML parseado ([API:Parsing wikitext](https://www.mediawiki.org/wiki/API:Parse)). Las llamadas se
  hacen secuencialmente con `maxlag=5` y el User-Agent identificable del proyecto.
- `download --mode crawl` ejecuta la enumeración y descarga el contenido a `crawl.sqlite3`. El estado
  y el último error se guardan por título; al repetir se omiten los ya descargados y se reintentan
  los fallidos. Los errores de transporte y las respuestas `maxlag` detienen el proceso dejando el
  resto pendiente. Se puede consultar la base con `serve`.
- Verificación final de esta entrega: `63 passed`, `download-wikipedia doctor` pasó y
  `git diff --check` terminó sin errores. Siguen pendientes los filtros por categoría/profundidad y
  la validación visual/performance del modo crawl; el modo ZIM sigue siendo el recomendado.

## 18 de diciembre de 2026 — Categorías para crawl

- `download --mode crawl` admite `--category` repetido y `--depth`; profundidad cero incluye los
  miembros directos y cada nivel extra permite recorrer subcategorías un nivel más. Sin categorías,
  se conserva el modo anterior de enumeración completa.
- Las categorías, sus cursores y el progreso de páginas se guardan en SQLite. El checkpoint se
  actualiza en la misma transacción que cada lote; al reanudar, idioma, categorías y profundidad deben
  coincidir con la base existente. Se excluyen miembros fuera del espacio principal.
- README y hoja de ruta actualizados. La suite completa local terminó con `76 passed`; las pruebas
  utilizan la API simulada y no hacen peticiones externas. `download-wikipedia doctor` pasó con
  Python 3.13.5 y libzim 4.1.0; también pasó `git diff --check`.
- Se generaron wheel y sdist de prueba en `/tmp/download-wikipedia-release-check/`; los metadatos
  reportan `download-wikipedia 0.1.0`, Python ≥3.11 y MIT, e incluyen `LICENSE`. No se añadieron
  artefactos generados al repositorio. La matriz CI sigue pendiente de subir y verificar.

## Alcance de 0.1 — aplazamiento de crawl

- Se decidió reservar `crawl` para 0.2. En la 0.1 la CLI ya no acepta `--mode crawl`, `--category` ni
  `--depth`; `serve` solo admite ZIM y el visor rechaza fuentes SQLite. La implementación queda en
  el árbol para retomarla después de validar contenido real.
- README, notas de versión y hoja de ruta actualizados. La validación real de crawl pasa a las tareas
  de 0.2; las pruebas mantienen cubierto el código interno ya desarrollado.
