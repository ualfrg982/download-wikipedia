# Resumen de trabajo

## 20 de diciembre de 2026 — Cierre de la GUI y matriz de validación 0.2

- Se quitó el registro duplicado de `WM_DELETE_WINDOW` y el cierre termina explícitamente el
  `mainloop` después de esperar a la cola y cerrar el visor.
- La protección de instancia única se movió a `gui.main()`, para cubrir tanto el `.exe` como el
  comando `download-wikipedia-gui`. Una segunda ejecución ahora enfoca la ventana existente sin
  crear un diálogo modal adicional.
- La prueba en Windows arrancó dos veces la última build, confirmó una única ventana Tk y le envió
  WM_CLOSE. Tras cerrar, no quedó ninguna ventana de la aplicación.
- La build Windows 10 y Debian 13/WSL quedan validadas por la persona usuaria. Pendientes: Windows 11
  y Linux Ubuntu 22.04/24.04, Debian 12/13; concretar el mínimo Linux antes de publicar.

## 20 de diciembre de 2026 — Metadatos, DPI y borrado en Windows

- El builder de Windows ahora incluye en las propiedades del `.exe` el editor `ualfrg982`, el
  nombre, la versión y el enlace al repositorio. Estos datos no sustituyen una firma Authenticode;
  SmartScreen aún puede mostrar avisos mientras el archivo no tenga reputación.
- Se añadió conciencia de DPI del sistema al manifiesto de Windows para evitar que Windows escale la
  ventana como bitmap en pantallas con escala distinta de 100 %.
- Al borrar un ZIM, la GUI cierra primero el servidor local de ese archivo para liberar el `Archive`
  de `libzim`; el gestor permite volver a abrirlo después. Las pruebas pasan: `143 passed`.
- Se reconstruyó el `.exe` Windows de 28 MB y se verificaron sus metadatos de versión y editor. Falta
  probar esta nueva build para confirmar el texto y el borrado en Windows.

## 20 de diciembre de 2026 — Liberación completa del ZIM al cerrar el visor

- La primera corrección no bastó: el `ThreadingHTTPServer` usaba hilos daemon y no esperaba a que
  acabaran las solicitudes antes de soltar el servidor. Ahora el servidor del visor drena los hilos
  activos al cerrarse, elimina la referencia de la clase handler y fuerza la recolección de ciclos
  que conservan `libzim.Archive`.
- Se reconstruyó `dist/download-wikipedia.exe` en Windows 10 x64 con metadatos, manifiesto DPI y este
  cierre. La suite pasa de nuevo: `143 passed`; `doctor` y `git diff --check` también pasan.
- Restart Manager identificó además un segundo proceso `download-wikipedia.exe` (PID 9436) como
  propietario del handle en la ruta reportada. Se añadió un mutex de instancia única para Windows;
  una segunda apertura ahora muestra un aviso y termina sin mantener archivos abiertos.
- Se regeneró el `.exe` con esa protección. Para validar el borrado, hay que cerrar todas las
  instancias anteriores y abrir una sola vez esta build nueva.

## 20 de diciembre de 2026 — Integración del logo

- Se incorporaron `logo/dw-logo.svg` como original editable y `logo/dw-logo.png` como recurso de
  ventana. El builder genera un ICO multirresolución a partir del PNG para el ejecutable Windows y
  el icono de la ventana.
- Se detectó que `iconbitmap(default=...)` no asignaba el ICO directamente a la ventana raíz. Ahora
  se aplica al icono de la raíz y al valor predeterminado para otras ventanas. El ejecutable de
  Temp y el del repositorio se compararon por SHA-256 y son idénticos.
- Se identificó que el handle seguía vivo por ciclos de referencias que contienen `libzim.Archive`;
  el wrapper no ofrece `Archive.close()`. El cierre ahora fuerza su recolección. Una prueba nativa de
  Windows con un ZIM sintético abrió el visor, lo cerró y borró el archivo en la misma ejecución.
- La build Windows se limita a una instancia para impedir que otra ventana retenga un ZIM durante el
  borrado. Falta comprobar el flujo completo desde la GUI con la build más reciente.

## 20 de diciembre de 2026 — Primer ejecutable nativo de Windows

- Se construyó `dist/download-wikipedia.exe` en Windows 10 x64 con Python 3.14.7 y PyInstaller
  6.22.3. El archivo mide 28 MB.
- El análisis del archivo confirma Tcl/Tk, `libzim.pyd`, `zim-9.dll`, las DLL ICU y `uuid`; la rueda
  de `libzim` 4.1.0 disponible para Windows x64 se instaló correctamente.
- Falta ejecutar la ventana y abrir un ZIM en Windows 10/11. El build está listo en la carpeta
  ignorada `dist/` del repositorio.

## 20 de diciembre de 2026 — Primer ejecutable PyInstaller

- Se añadió la dependencia opcional PyInstaller 6.22.3, una entrada para la GUI y un builder de un
  solo archivo que recoge Tkinter y el módulo nativo `libzim`.
- En Debian 13/WSL x86_64 se generó `dist/download-wikipedia` (24 MB). La inspección del archivo
  confirma que incluye `libtcl8.6.so`, `libtk8.6.so`, los datos Tcl/Tk y `libzim.abi3.so` junto con
  `libzim.so.9`. La prueba manual confirmó que la ventana abre, los enlaces funcionan y el visor
  abre correctamente un ZIM.
- La propuesta para iniciar compatibilidad Linux es construir en Ubuntu 22.04 y probar Ubuntu
  22.04/24.04 y Debian 12/13. La versión mínima queda pendiente de confirmación; PyInstaller requiere
  construir en la versión Linux más antigua objetivo porque no empaqueta `glibc`.

## 20 de diciembre de 2026 — Enlaces en WSL y destinos de distribución

- Los enlaces de Intro usan el mismo abridor del visor, que llama a `explorer.exe` en WSL y al
  navegador predeterminado en Linux/Windows nativos.
- Se concretó el objetivo de plataforma en Windows 10/11 x86_64 y Linux x86_64 para distros modernas
  basadas en Debian/Ubuntu. Faltan las versiones mínimas concretas y comprobar si un build Linux
  generalista puede incluir Tcl/Tk y las bibliotecas nativas de `libzim` para todos esos entornos.

## 20 de diciembre de 2026 — Limpieza de cancelación y alcance 0.3

- Al cancelar una descarga activa, el servicio elimina el `.part` y la GUI retira su carpeta de
  variante si queda vacía; la carpeta de la ubicación seleccionada se conserva.
- Se quitaron las filas sintéticas del catálogo. La pestaña queda vacía mientras carga y muestra un
  error claro si no hay catálogo disponible.
- La pestaña Intro añade enlaces accesibles por ratón y teclado a GitHub y a la licencia MIT.
- Los enlaces de Intro comparten la ruta de apertura del visor: usa `explorer.exe` en WSL para abrir
  el navegador de Windows y el navegador predeterminado del sistema en Linux/Windows nativos.
- Se trasladó `crawl` a 0.3 y se anotaron para esa versión los paquetes de idioma externalizados,
  las descargas paralelas, la revisión del límite de 100 GB y una edición con imágenes.
- La suite completa tras estos cambios pasó: `142 passed`; también pasaron `download-wikipedia doctor`
  y `git diff --check`.

## 20 de diciembre de 2026 — Navegación y selección durante el progreso

- `Descargada - Ver` desde Wikipedias ahora selecciona la edición en Descargadas; el visor se abre
  solamente desde su fila en Descargadas.
- Los refrescos de progreso preservan selección y foco por identidad de idioma, variante, carpeta y
  edición, incluso si una fila cambia de parcial a completa. Las acciones se distinguen con corchetes
  y cursor de mano.

## 20 de diciembre de 2026 — Acciones y progreso en las listas

- El catálogo muestra las acciones junto al estado: Descargar, En cola - Cancelar, porcentaje - Ver,
  Descargada - Ver e Incompleta - Ver. Cancelar desde la cola no pide confirmación; Ver abre el
  parcial activo en Descargadas.
- Descargadas presenta el avance en porcentaje - Cancelar y el tamaño descargado frente al total
  conocido. Cancelar desde esa fila limpia el parcial y actualiza la lista.
- Al ordenar por Estado/acción, las tareas en espera conservan el orden FIFO. Las flechas de orden
  aparecen antes del título (`↑ Tamaño`, `↓ Tamaño`).
- Pruebas focalizadas de catálogo, progreso y biblioteca: `28 passed`.

## 20 de diciembre de 2026 — Borrado seguro desde Descargadas

- El botón Eliminar descargas se habilita con selección múltiple y pide confirmación con idioma,
  variante y ruta. Vuelve a validar cada elemento al confirmar para rechazar rutas fuera de la
  ubicación elegida, enlaces simbólicos y entradas que hayan cambiado.
- En carpetas estándar elimina el ZIM validado y `manifest.json`; elimina la carpeta de la edición
  solo si queda vacía y nunca si es la ubicación seleccionada. Para parciales elimina solo el `.part`.
  Los ZIM sueltos eliminan solo el archivo y conservan siempre su carpeta contenedora.
- La biblioteca muestra ZIM sueltos reconocibles para que puedan abrirse y eliminarse. Pruebas
  cubren selección, raíz preservada, archivos ajenos, parcial, ZIM suelto y rutas fuera de la raíz.

## 20 de diciembre de 2026 — Indicadores de orden y propuesta de borrado

- Las tablas de Wikipedias y Descargadas muestran `↑` o `↓` en el encabezado ordenado; los demás
  encabezados quedan sin flecha. Al ordenar o volver a renderizar/actualizar una lista, la vista
  regresa al primer elemento y conserva el criterio de orden.
- Se documentó una propuesta conservadora de borrado: eliminar solo los archivos de la edición
  validada y quitar su carpeta únicamente si queda vacía; para ZIM suelto, borrar solo el archivo.
  La decisión queda pendiente y no se implementó el borrado.
- Pruebas focalizadas de catálogo y ordenación: `6 passed`.

## 20 de diciembre de 2026 — Biblioteca recursiva y cola de descargas de la GUI

- La biblioteca local busca ediciones hasta dos carpetas intermedias bajo la ruta elegida, sin
  seguir enlaces simbólicos. Las carpetas nuevas incluyen idioma y variante (`WIKIPEDIA_ES_nopic`,
  `WIKIPEDIA_ES_mini`); las carpetas antiguas `WIKIPEDIA_ES` siguen siendo reconocibles.
- La CLI crea carpetas con el sufijo de variante. La GUI conecta Descargar a una cola FIFO serial,
  consulta tamaño exacto antes de transferir, aplica el límite de 100 GB, publica progreso y estados,
  verifica SHA-256 cuando el servidor lo ofrece y escribe `manifest.json` al completar. Cancelar
  tareas activas/en cola o cerrar la ventana limpia el parcial; al cerrar se espera la limpieza.
- Pruebas nuevas cubren búsqueda anidada, compatibilidad del nombre anterior, orden serial,
  cancelaciones, descarte de cola y escritura de manifiesto. Suite completa: `127 passed`;
  `download-wikipedia doctor` y `git diff --check` pasaron. `pytest` usó el espejo HTTP local y no
  hizo peticiones a Internet.

## 19 de diciembre de 2026 — Ajustes de controles y documentación de 0.2

- En Wikipedias, `All` ahora aparece primero y queda seleccionado al iniciar. El botón Actualizar lista
  se movió a la barra superior, junto al selector de variante.
- En Descargadas se añadió el botón Eliminar descargas a la izquierda de Actualizar descargas. Está
  deshabilitado y no tiene acción hasta implementar el flujo de confirmación/borrado.
- Se reescribió `INTERFAZ-USUARIO.md` para documentar la estructura por módulos, el estado real de
  cada pestaña, decisiones de funcionamiento y las tareas pendientes para completar 0.2. Se amplió
  el mapa de archivos de README y se separaron en ROADMAP las tareas de descarga/cancelación y borrado.
- No se ejecutaron pruebas, según la instrucción del usuario; `git diff --check` terminó sin errores.

## 19 de diciembre de 2026 — Tamaños, filtros y apertura del visor desde Tkinter

- Las etiquetas de tamaño del catálogo se convierten al formato `506.0 MB`/`3.8 GB` usado por
  Descargadas. La ordenación parsea unidades y ordena por bytes; las fechas se ordenan
  cronológicamente.
- La pestaña Wikipedias ahora permite elegir `nopic`, `mini` o `all`; `all` combina las dos cachés y
  distingue dos ediciones del mismo idioma. Variante se colocó antes de Edición. Descargadas ahora
  incluye Variante entre Tamaño y Descarga y filtra por `all`/`nopic`/`mini`.
- `LocalViewerManager` arranca un servidor ZIM local en puerto efímero, espera respuesta, abre el
  navegador (incluida la ruta de Explorer para WSL) y reutiliza servidores por archivo. El clic en
  Abrir no bloquea Tkinter; al cerrar la aplicación detiene sus servidores.
- Tests cubren formato/orden numérico, combinación y filtro de catálogos, reutilización/cierre del
  visor y apertura HTTP con el ZIM sintético. Suite completa: `120 passed`; las pruebas focalizadas
  volvieron a pasar (`15 passed`), junto con `doctor` y `git diff --check`.

## 19 de diciembre de 2026 — Corrección de catálogo y ruta de biblioteca

- Se reprodujo el fallo contra el índice actual: Kiwix entrega un listado Apache en `<pre>`, no una
  tabla con `<tr>/<td>`. `parse_catalog_listing` ahora admite ambos formatos y extrae el tamaño del
  texto que sigue al enlace. Una prueba local incluye ediciones `nopic`, `mini` y una variante de
  tema que debe excluirse.
- `discover_downloads` ahora admite tanto la carpeta padre de las wikis como una carpeta
  `WIKIPEDIA_*` elegida directamente. La configuración existente apuntaba a
  `/home/Fran/src/download-wikipedia/WIKIPEDIA_SIMPLE`; el escaneo encuentra allí `simple mini`
  2026-09 y comprueba su tamaño de 530,482,005 bytes contra el manifiesto.
- Verificación manual directa de los servicios reales: 319 ediciones `nopic`, 65 `mini`, nombres de
  575 idiomas (incluye Spanish y Simple English). Las pruebas automáticas continúan usando datos
  simulados.
- Suite completa tras estos cambios: `114 passed`; `download-wikipedia doctor` y `git diff --check`
  pasaron.

## 19 de diciembre de 2026 — Descubrimiento local e integración del catálogo

- `library.discover_downloads` busca únicamente carpetas directas `WIKIPEDIA_*`. Considera completa
  una descarga si hay manifiesto válido, el ZIM existe y su tamaño coincide; detecta archivos `.part`
  reconocidos por nombre y los presenta como incompletos. Omite carpetas ajenas, JSON dañados,
  tamaños discrepantes, symlinks y rutas maliciosas, incluyendo separadores Windows en Linux.
- La pestaña Descargadas ahora explora la carpeta configurada, muestra tamaños/fechas localizados y
  tiene un botón de actualización para detectar cambios externos. Todavía no abre ni cancela filas.
- La pestaña Wikipedias carga el catálogo real y los nombres EN/ES en un hilo de fondo, muestra el
  tamaño publicado y la edición, permite elegir `nopic`/`mini` y refrescar. La caché evita peticiones
  repetidas; si no hay catálogo disponible se conserva el listado sintético claramente identificado.
- Se añadieron tests del descubrimiento y del formato de filas/localización; pruebas específicas:
  `23 passed`. Suite completa: `112 passed`; `doctor` y `git diff --check` pasaron. Falta revisar
  visualmente la ventana con catálogo real y probar la actualización de la biblioteca desde la GUI.

## 19 de diciembre de 2026 — Prototipo Tkinter y preferencias

- `config.py` guarda idioma (`en`/`es`) y carpeta de descargas en XDG Config bajo Linux o AppData
  bajo Windows. El JSON se escribe mediante reemplazo atómico; si falta o no es válido, usa inglés
  y `~/Downloads/download-wikipedia`.
- `gui.py` presenta las pestañas Intro, Wikipedias y Descargadas. Permite cambiar idioma y carpeta,
  muestra instrucciones y tablas de muestra EN/ES que se pueden ordenar. El texto de la interfaz
  identifica claramente que las filas y acciones son ficticias, hasta conectar catálogo y descargas.
- Se añadió el ejecutable de desarrollo `download-wikipedia-gui`; el prototipo se ejecuta con el
  Python instalado, todavía no es el paquete autónomo planeado para publicar.
- Pruebas nuevas cubren guardado/lectura, JSON corrupto, valores inválidos, ruta XDG y traducciones.
  La suite completa pasó con `104 passed`; `doctor` y `git diff --check` pasaron. También se
  verificó la entrada de consola del nuevo comando. La comprobación visual en una sesión de escritorio
  queda pendiente.

## 19 de diciembre de 2026 — Servicio de descarga compartido para 0.2

- `download_service.download_release` ahora proporciona la operación común para CLI y GUI. Devuelve
  ruta, tamaño y estado de verificación SHA-256; los eventos `DownloadProgress` contienen bytes
  recibidos, total conocido y velocidad, además de una fracción calculada cuando hay total.
- `fetch.download_file` admite un callback de progreso y cancelación cooperativa entre bloques. La
  CLI sigue usando el servicio con salida de terminal y conserva `.part` para su reanudación. El uso
  directo del servicio borra el parcial tanto al cancelar como ante errores, según el flujo acordado
  para la GUI. Si el llamador no conoce el tamaño, el servicio consulta el valor exacto y verifica el
  límite configurado antes de pedir el SHA o iniciar la transferencia.
- Se añadieron pruebas para el progreso, cancelación antes y durante la transferencia, limpieza de
  parciales por la GUI y conservación para reanudar. Las pruebas que usan el espejo localhost
  requieren permiso de red local; la primera ejecución en sandbox quedó bloqueada. Tras corregir una
  aserción del evento inicial de cero, se añadieron casos de tamaño exacto y límite configurado. La
  suite completa pasó con `98 passed`; `doctor` y `git diff --check` también pasaron.
- Queda pendiente descubrir las descargas ya presentes en la carpeta local y construir la cola/GUI.

## 19 de diciembre de 2026 — Inicio del catálogo para 0.2

- Confirmado: durante el desarrollo se usará Python; la distribución final será un ejecutable
  autónomo de un solo archivo por sistema operativo. Las descargas de la GUI irán en una cola FIFO,
  con una sola transferencia activa.
- `sources/zim.py` ahora puede analizar el índice global de Kiwix y quedarse con la edición más
  reciente de `nopic` o `mini` por idioma; el índice aporta una etiqueta de tamaño aproximada, mientras
  que la descarga debe consultar el tamaño exacto antes de iniciarse. Una consulta sirve el catálogo,
  en lugar de lanzar un `HEAD` por cada idioma. El índice público confirma las columnas de fecha y
  tamaño y nombres como `en-simple` y `be-tarask`.
- Se corrigió el mapeo de códigos con guion al nombre del archivo (por ejemplo `be-tarask`) y se
  añadieron pruebas simuladas. `tests/test_zim_source.py` y `tests/test_naming.py`: `20 passed`.
- Entorno local: Python 3.13.5 y `libzim` 4.1.0. Al comprobarlo, Tkinter faltaba en Debian 13/WSL;
  el usuario instaló el paquete del sistema y confirmó que ya funciona.
- Decisión confirmada: en la GUI 0.2, cancelar, cerrar normalmente o fallar elimina el `.part`; al
  cerrar se vacía la cola. No se persisten parciales ni cola, ni habrá pausa/reanudación explícita.
  La reanudación existente de la CLI 0.1 se conserva.

## 19 de diciembre de 2026 — Caché y nombres del catálogo

- `sources/catalog.py` persiste el catálogo `nopic`/`mini` en la carpeta de caché del usuario
  (XDG en Linux, LocalAppData en Windows). Usa una copia reciente durante 24 horas, ofrece refresco
  explícito y, si falla la red, entrega la última copia con fecha/aviso; sin caché, da un error que
  pide comprobar la conexión. La escritura del JSON es atómica y una caché inválida se descarta.
- Los nombres EN/ES se consultan en una única llamada al API de MediaWiki por idioma de interfaz,
  se cachean por separado y convierten `en-simple` a `simple`. Si no existe un nombre, se muestra el
  código. El tamaño mostrado sigue siendo el redondeado por el índice; el servicio de descarga tendrá
  que consultar el tamaño exacto antes de iniciar.
- Tests nuevos usan respuestas simuladas y cubren caché reciente, refresco, fallback offline, JSON
  corrupto y nombres localizados. La suite completa terminó con `89 passed`; `doctor` y
  `git diff --check` pasaron. No se hicieron peticiones a Internet durante las pruebas.

## 19 de diciembre de 2026 — Inicio de planificación de 0.2

- El usuario confirmó la publicación de 0.1.0 y que la matriz GitHub Actions de Ubuntu 22.04/24.04 ×
  Python 3.11/3.13 terminó en verde. La interfaz Tkinter de escritorio pasa a ser el objetivo de 0.2.
- Se detectaron referencias de estado antiguas en README/ROADMAP; actualizar para indicar que 0.1 ya
  está publicada. La guía de interfaz define tres pestañas y EN/ES, pero deja pendientes decisiones
  de distribución y operación de descargas; el orden propuesto separa servicios, prototipo, conexión
  de tareas y empaquetado nativo.
- En Debian 13/WSL, `doctor` detecta Python 3.13.5 y `libzim` 4.1.0, pero `tkinter` no está instalado
  ni en el intérprete base ni en `.venv`. Hace falta instalar el paquete Tcl/Tk de Debian antes de
  ejecutar la GUI localmente; no bloquea el diseño ni las pruebas unitarias sin ventana.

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
## 20 de diciembre de 2026 — Carga de libzim en el ejecutable

- Tras la prueba manual en WSL, el visor informaba que faltaba `libzim` al abrir un ZIM.
- Se cambió el acceso al API para inicializar primero la extensión `libzim` y luego obtener
  `reader`, `search` y `suggestion` desde el módulo raíz. PyInstaller no reconoce esos módulos
  dinámicos como imports independientes.
- Se reconstruyó `dist/download-wikipedia` en Debian 13/WSL; la prueba con un ZIM real confirmó la
  carga correcta del visor. Si vuelve a fallar otra dependencia, el mensaje incluye el detalle.
- PyInstaller tampoco detectaba la dependencia dinámica `uuid`; se añadió como import explícito. La
  prueba manual confirmó después que el visor ya abre correctamente el ZIM en WSL.
