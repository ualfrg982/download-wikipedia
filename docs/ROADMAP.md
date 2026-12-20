# Hoja de ruta

Marca `[x]` al completar. Criterios de aceptación entre paréntesis.

## Hecho

- [x] Estructura del proyecto, CLI (`download`, `serve`, `info`, `get`, `doctor`), tests sin red.
- [x] Nombre de salida `WIKIPEDIA_<IDIOMA>_<VARIANTE>`, validación de idioma, `manifest.json`.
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
- [x] Probar `nopic` de un idioma mediano. Medir RAM, tiempo de arranque y latencia de búsqueda.
      `es nopic` 2026-10 (12,4 GiB) completado y verificado por SHA-256. En Debian 13/WSL2:
      arranque 0,52 s; RSS 81,8 MB al abrir y unos 155 MB tras las consultas; búsqueda de texto
      mediana 328,8 ms. Ver más rutas en `WORKLOG.md`.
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

## Fase 4 — Modo `crawl` (aplazado a 0.3)

- [x] Enumerar títulos con `list=allpages` (paginando con `continue`).
      `sources/crawl.py` ya expone un iterador reanudable por cursor, con límite de lote y un
      límite opcional de títulos para pruebas parciales. Validado con la API española en 3 llamadas.
- [x] Enumerar títulos con estado y cursor reanudable en SQLite.
      Cada lote y el cursor siguiente se guardan en la misma transacción.
- [x] Añadir selección repetible de categorías y profundidad de subcategorías, con cursores
      reanudables y comprobación de que la configuración coincida al continuar.
- [x] Almacén SQLite con HTML comprimido y búsqueda paginada por título.
- [x] Servir el almacén SQLite desde `server.py` con la misma interfaz del visor ZIM.
- [x] Descargar páginas HTML enumeradas y actualizar su estado/progreso en SQLite.
      `download --mode crawl` guarda éxitos y fallos en `crawl.sqlite3`, muestra progreso,
      reanuda pendientes/reintenta errores y se detiene ante fallos de transporte o `maxlag`.

La implementación experimental queda en el árbol de trabajo para retomarla en 0.3, pero no se expone
desde la CLI ni el visor de la release 0.1/0.2. Antes de publicarla habrá que validar una descarga
pequeña real y servirla desde SQLite.

## Fase 5 — Release 0.1

- [x] Completar README de usuario e incluir una captura real del visor.
- [x] Licencia MIT añadida en `LICENSE`, con titular alineado al usuario del repositorio.
- [x] CI inicial de GitHub Actions con `pytest` para Python 3.11 y 3.13 (el usuario confirmó verde).
- [x] Matriz CI con Ubuntu 22.04/24.04, Python 3.11/3.13 y comprobación `pipx install .` en cada
      combinación. Confirmada en verde en GitHub.
- [x] Instalar con `pipx` desde el checkout en Debian 13/WSL2.
- [x] Subcomando `update`: comparar `manifest.json` con la última edición disponible y descargar
      la nueva sin borrar la edición anterior; el manifiesto cambia al completar la descarga.
- [x] Aplazar `crawl` a 0.3 y excluirlo de los comandos de descarga y del visor de 0.1/0.2.
- [x] Preparar notas de versión 0.1.0: [`RELEASE-NOTES-0.1.0.md`](RELEASE-NOTES-0.1.0.md).
- [x] Preparar wheel/sdist de 0.1 sin módulos de `crawl`, comprobar sus metadatos y SHA-256 en
      [`Releases/Release 0.1`](../Releases/Release%200.1/RELEASE-CONTENTS.md).
- [x] Confirmar en GitHub la matriz CI actualizada y publicar `0.1.0`.

## Versión 0.2

- [x] Definir como destinos Windows 10/11 x86_64 y Linux x86_64 para versiones modernas de Debian,
      Ubuntu y distribuciones derivadas.
- [x] Fijar el alcance de plataformas de 0.2: Windows 10 x86_64 y Linux x86_64 con Ubuntu 22.04
      como base de construcción y Ubuntu 22.04/24.04 como matriz Linux. Debian 13/WSL conserva la
      validación manual ya realizada. Debian 12 y Windows 11 quedan fuera de esta release.
- [x] Verificar Tkinter, `libzim` y el flujo de descarga/visor en Windows 10 x64 y Debian 13/WSL.
- [ ] Verificar la build final en Windows 10 y Linux x86_64: Ubuntu 22.04/24.04. Debian 13/WSL ya
      tiene validación manual del prototipo; Debian 12 y Windows 11 quedan fuera de 0.2.
- [x] Generar los prototipos `--onefile` para Linux x86_64 y Windows x86_64, incluyendo Tcl/Tk y
      `libzim`. Falta confirmar compatibilidad del build Linux en la matriz objetivo.
- [x] Preparar builder PyInstaller `--onefile` y construir el primer archivo Linux x86_64 en Debian
      13/WSL; revisar que el archivo contiene Tkinter y `libzim`.
- [x] Probar visualmente el prototipo Linux en WSL y abrir un ZIM con el ejecutable.
- [x] Construir el `.exe` en Windows 10 x64 con Python 3.14.7 e inspeccionar que contiene Tcl/Tk,
      `libzim`, sus DLL y `uuid`.
- [x] Probar visualmente el `.exe` y abrir/descargar/borrar ZIM en Windows 10 x64.
- [x] Probar el cierre de la última build Windows; tras enviar WM_CLOSE queda cero ventanas de la app.
- [x] Excluir Windows 11 y Debian 12 de la validación requerida para 0.2 por falta de acceso a sus
      ISO; quedan fuera del alcance de compatibilidad declarado para esta versión.
- [x] Confirmar una descarga activa a la vez; selecciones adicionales esperan en una cola FIFO.
      Al cancelar se elimina el `.part` y la carpeta de variante si queda vacía; al cerrar se
      descarta la cola. No habrá persistencia ni pausa/reanudación explícita en 0.2.
- [x] Añadir parser del índice global Kiwix: selecciona la edición más reciente por idioma/variante
      y captura la etiqueta de tamaño con una sola respuesta del catálogo.
- [x] Completar catálogo con caché persistente de 24 h, refresco manual/fallback offline y nombres
      localizados EN/ES; usar el código como alternativa si falta una traducción.
- [x] Extraer el servicio de descarga compartido por CLI/GUI, con progreso estructurado y
      cancelación cooperativa; la política de GUI elimina el `.part` y la CLI conserva reanudación.
- [x] Implementar descubrimiento de descargas completas y `.part` en la biblioteca local, validar
      manifiestos/rutas y presentar los resultados en Descargadas.
- [x] Implementar configuración persistente en XDG (Linux) / AppData (Windows) para el idioma de
      interfaz y carpeta de descargas; crear ventana Tkinter con tres pestañas, localización EN/ES y
      ordenación básica.
- [x] Conectar a la GUI el catálogo real y los nombres EN/ES con caché, carga en trabajador y
      actualización manual; mostrar error/estado vacío si no hay catálogo, sin filas sintéticas.
- [x] Conectar la acción Abrir de Descargadas al visor local: iniciar servidor en puerto libre,
      esperar a que responda, abrir el navegador y reutilizar el servidor por edición.
- [x] Ordenar tamaños numéricamente, presentar sus unidades igual en ambas pestañas y ordenar las
      fechas cronológicamente; colocar Variante antes de Edición y añadir el filtro en Descargadas.
- [x] Añadir la variante `all` al selector de Wikipedias (selección predeterminada), mover Actualizar
      lista a la barra superior y añadir Eliminar descargas deshabilitado como marcador visual.
- [x] Buscar descargas hasta dos carpetas intermedias bajo la ubicación elegida y distinguir
      ediciones con `WIKIPEDIA_<IDIOMA>_<VARIANTE>`.
- [x] Mostrar una flecha en la columna ordenada y volver al inicio al ordenar o actualizar las
      listas de Wikipedias y Descargadas.
- [x] Conectar descargas desde el catálogo a la cola, reflejar progreso/estados y permitir cancelar;
      al cerrar, vaciar la cola y borrar el parcial activo. Cubrir cola serial, eventos, cancelación,
      limpieza y escritura de manifiesto con pruebas sin Internet.
- [x] Mostrar acciones junto al estado, ordenar Descargadas/completa, activa y cola FIFO, abrir
      parciales desde el catálogo y cancelar desde Descargadas.
- [x] Implementar la acción Eliminar con selección y confirmación; borrar solo los archivos de la
      Wikipedia elegida y habilitar el botón marcador. La ubicación seleccionada nunca se elimina;
      un ZIM suelto tampoco elimina su carpeta. Añadir pruebas de parciales y protección de archivos ajenos.
- [ ] Validar visualmente la ventana y el ejecutable final en Windows 10 y en Ubuntu 22.04/24.04.
- [ ] Preparar la release 0.2: fijar versión, escribir notas de versión, generar builds finales por
      plataforma, registrar SHA-256 y publicar los artefactos.

Preparación iniciada: la versión del proyecto está fijada provisionalmente en `0.2.0` y el borrador
de notas está en [`RELEASE-NOTES-0.2.0.md`](RELEASE-NOTES-0.2.0.md). La publicación sigue bloqueada
hasta cerrar la matriz de validación de escritorio, generar los builds finales y registrar sus
SHA-256.

## Versión 0.3 — Trabajo futuro

- [ ] Completar y validar `crawl` con una descarga real pequeña, reanudación y servicio desde SQLite;
      decidir cómo exponerlo en CLI/GUI.
- [ ] Externalizar los paquetes de idioma de la interfaz.
- [ ] Evaluar descargas en paralelo.
- [ ] Revisar/eliminar el límite fijo de 100 GB.
- [ ] Incorporar una edición o formato con imágenes y revisar su tamaño, licencias y compatibilidad.

La interfaz gráfica descrita en `INTERFAZ-USUARIO.md` queda para la versión 0.2; no forma parte
del alcance de la primera release.
