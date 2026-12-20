# Interfaz de escritorio

## Estado actual de la versión 0.2

La aplicación de escritorio se desarrolla con Tkinter y se ejecuta con Python. La distribución
planeada es un ejecutable autónomo por sistema operativo. La GUI ya permite configurar idioma y ruta,
consultar el catálogo real, descubrir archivos locales, abrir una Wikipedia descargada en el
navegador y descargar ediciones desde el catálogo.

El selector de variante de **Wikipedias** muestra `All`, `nopic` y `mini`, en ese orden, y empieza en
`All`. **Actualizar lista** está en la barra superior, a la derecha del selector. En **Descargadas**,
la columna Variante está entre Tamaño y Descarga y el filtro ofrece las mismas opciones. **Eliminar
descargas** se habilita con una selección válida y pide confirmación. **Actualizar descargas** vuelve
a explorar la ruta configurada.

## Estructura del proyecto

| Archivo | Responsabilidad |
|---|---|
| `src/download_wikipedia/gui.py` | Ventana Tkinter, pestañas, localización, tablas y coordinación de trabajadores. |
| `src/download_wikipedia/config.py` | Preferencias EN/ES y ruta local, guardadas en XDG Config o AppData. |
| `src/download_wikipedia/library.py` | Descubrimiento de ZIM completos y `.part`, validación de manifiestos. |
| `src/download_wikipedia/local_viewer.py` | Arranque, reutilización y cierre de servidores locales para la GUI. |
| `src/download_wikipedia/download_service.py` | Servicio de descarga compartido con la CLI, progreso y cancelación. |
| `src/download_wikipedia/gui_download_queue.py` | Cola FIFO serial, cancelación, eventos y escritura del manifiesto de la GUI. |
| `scripts/gui_entry.py` y `scripts/build_gui.py` | Entrada de GUI y builder PyInstaller de un solo archivo. |
| `src/download_wikipedia/fetch.py` | Transporte HTTP, reintentos, reanudación CLI y SHA-256. |
| `src/download_wikipedia/manifest.py` | Lectura y escritura del manifiesto de cada Wikipedia. |
| `src/download_wikipedia/server.py` | Visor web local para archivos ZIM, búsquedas y recursos. |
| `src/download_wikipedia/sources/zim.py` | Ediciones Kiwix, parser de índices Apache/HTML y descargas ZIM. |
| `src/download_wikipedia/sources/catalog.py` | Caché del catálogo y nombres de idiomas EN/ES. |
| `src/download_wikipedia/cli.py` | Comandos de terminal de la versión 0.1. |
| `src/download_wikipedia/sources/crawl.py` y `sqlite_store.py` | Backend experimental aplazado; no está conectado al flujo de 0.1/GUI. |
| `tests/` | Suite sin Internet: espejo HTTP local, ZIM sintético y pruebas de servicios/UI sin ventana. |
| `docs/ROADMAP.md` | Fases del proyecto y estado de las tareas de 0.2. |
| `docs/WORKLOG.md` | Historial de decisiones, implementación y verificaciones. |
| `Releases/Release 0.1/` | Archivos preparados para la publicación manual de la versión 0.1. |

## Funcionalidad ya conectada

### Intro

- Inglés por defecto y selector English/Español.
- Ruta editable y botón Examinar; las preferencias persisten entre ejecuciones.
- Se conserva la selección aunque se introduzca directamente la carpeta `WIKIPEDIA_*` o su carpeta
  padre.

### Wikipedias

- El catálogo Kiwix y los nombres localizados se cargan en un hilo de trabajo, con caché persistente
  y refresco manual. Si no se puede cargar, se informa del error y no se insertan filas sintéticas.
- `All` combina las ediciones `nopic` y `mini`; puede haber dos filas para un mismo idioma.
- El tamaño se presenta como en Descargadas y se ordena numéricamente. Las columnas son Código,
  Idioma, Tamaño, Variante, Edición y Estado/acción.
- Descargar añade una tarea a la cola FIFO. Se muestran `Descargar`, `En cola - Cancelar` o
  `27% - Ver`; al ordenar ascendentemente Estado/acción aparecen primero las descargas completas,
  luego la activa y después la cola en orden FIFO. El mismo control cancela las tareas en cola o abre
  su parcial en Descargadas mientras están activas.
  `Descargada - Ver` lleva a la edición en Descargadas; el visor se abre desde esa pestaña.

### Descargadas

- `library.discover_downloads` busca recursivamente hasta dos carpetas intermedias y también reconoce
  si la ruta seleccionada ya es una carpeta de Wikipedia. Las ediciones nuevas usan
  `WIKIPEDIA_<IDIOMA>_<VARIANTE>`; también se reconocen carpetas con el nombre anterior.
- Una edición completa requiere manifiesto legible, ZIM presente y tamaño coincidente. También se
  detectan parciales y ZIM sueltos con nombres reconocibles; los parciales no se reanudan desde la GUI.
- El parcial activo muestra porcentaje y acción Cancelar. El tamaño presenta los bytes descargados y
  el total conocido, por ejemplo `6.5 GB / 12.4 GB`; cancelar elimina el parcial sin confirmación.
- Las acciones aparecen entre corchetes y el puntero cambia al pasar sobre ellas. La fila seleccionada
  se conserva mientras se actualiza el progreso.
- El catálogo y la biblioteca muestran solo datos reales; si el catálogo no está disponible, se
  informa del error sin insertar filas de muestra.
- Las columnas son Código, Idioma, Tamaño, Variante, Descarga y Estado/acción. El filtro por variante
  vuelve a mostrar `All`, `nopic` y `mini`; el tamaño y las fechas se pueden ordenar.
- Abrir inicia el servidor local en un puerto libre y abre la portada en el navegador. El servidor
  se reutiliza por archivo y se detiene al cerrar la aplicación.
- La selección múltiple habilita Eliminar descargas. La confirmación muestra idioma, variante y ruta.
- El borrado elimina solo el ZIM verificado y su manifiesto, o solo el `.part`/ZIM suelto elegido.
  Retira la carpeta de la edición únicamente si queda vacía; la ubicación seleccionada nunca se borra.

## Decisiones de funcionamiento para 0.2

- Solo habrá una descarga activa. Las solicitudes adicionales esperan en una cola FIFO.
- Cancelar, cerrar la ventana o fallar una descarga de la GUI elimina su `.part`. Al cerrar se vacía
  la cola en memoria. No se guardan parciales ni la cola; la CLI conserva la reanudación actual.
- La GUI y sus trabajadores se comunican mediante colas de eventos; ningún trabajador actualiza
  widgets directamente.
- El límite predeterminado es 100 GB por archivo. El tamaño exacto se consulta antes de iniciar la
  descarga, aunque la etiqueta del catálogo sea aproximada.
- Borrar una Wikipedia eliminará solo sus archivos y manifiesto, nunca la carpeta padre completa.
- Los estados internos previstos son disponible, en cola, descargando, incompleta, descargada y
  error. Una fila completa externa a la GUI requiere manifiesto y ZIM coherentes.

## Pendiente para completar la versión 0.2

1. Fijar las versiones mínimas concretas de Linux que se probarán dentro del objetivo Debian/Ubuntu
   moderno x86_64 y confirmar compatibilidad con sus distribuciones derivadas.
2. Verificar Tkinter y `libzim` de forma nativa en Windows 10/11 x86_64 y en la matriz Linux acordada.
3. Empaquetar sin instalación de Python: un ejecutable Windows x86_64 y, si es compatible, un
   ejecutable Linux x86_64 generalista. Incluir Tcl/Tk y `libzim`, comprobar si Linux necesita builds
   por versión y revisar visualmente la ventana en todos los entornos.

El procedimiento y los límites del prototipo PyInstaller están en [`BUILD-EXECUTABLE.md`](BUILD-EXECUTABLE.md).

El backend `crawl` pasa a 0.3. El plan de esa versión también contempla externalizar paquetes de
idioma, evaluar descargas en paralelo, revisar el límite fijo de 100 GB e incorporar una edición con
imágenes.

## Regla de borrado implementada

La operación actúa sobre la edición seleccionada y nunca borra recursivamente una carpeta.
Para una edición con manifiesto válido, se borran únicamente el ZIM que el manifiesto referencia y
`manifest.json`; después se intenta borrar la carpeta solo si quedó vacía. Si contiene otros archivos,
se conserva. Para un parcial seleccionado se borra solo ese `.part`, aplicando la misma regla de
carpeta vacía. Para un ZIM suelto se elimina únicamente ese archivo, nunca su carpeta contenedora.
La confirmación muestra idioma, variante y ruta. La ubicación seleccionada se conserva incluso si
queda vacía.

La matriz de checks vigente está en [ROADMAP.md](ROADMAP.md); los cambios y resultados de ejecución se
registran en [WORKLOG.md](WORKLOG.md).
