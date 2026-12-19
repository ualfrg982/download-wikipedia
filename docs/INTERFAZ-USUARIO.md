# Interfaz de escritorio

## Estado actual de la versión 0.2

La aplicación de escritorio se desarrolla con Tkinter y se ejecuta con Python. La distribución
planeada es un ejecutable autónomo por sistema operativo. La GUI ya permite configurar idioma y ruta,
consultar el catálogo real, descubrir archivos locales y abrir una Wikipedia descargada en el
navegador. Todavía no inicia ni administra descargas.

El selector de variante de **Wikipedias** muestra `All`, `nopic` y `mini`, en ese orden, y empieza en
`All`. **Actualizar lista** está en la barra superior, a la derecha del selector. En **Descargadas**,
la columna Variante está entre Tamaño y Descarga y el filtro ofrece las mismas opciones. **Eliminar
descargas** está visible pero deshabilitado: su comportamiento aún no está implementado. **Actualizar
descargas** vuelve a explorar la ruta configurada.

## Estructura del proyecto

| Archivo | Responsabilidad |
|---|---|
| `src/download_wikipedia/gui.py` | Ventana Tkinter, pestañas, localización, tablas y coordinación de trabajadores. |
| `src/download_wikipedia/config.py` | Preferencias EN/ES y ruta local, guardadas en XDG Config o AppData. |
| `src/download_wikipedia/library.py` | Descubrimiento de ZIM completos y `.part`, validación de manifiestos. |
| `src/download_wikipedia/local_viewer.py` | Arranque, reutilización y cierre de servidores locales para la GUI. |
| `src/download_wikipedia/download_service.py` | Servicio de descarga compartido con la CLI, progreso y cancelación. |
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
  y refresco manual. Si no se puede cargar, se informa del error y se conservan filas de muestra.
- `All` combina las ediciones `nopic` y `mini`; puede haber dos filas para un mismo idioma.
- El tamaño se presenta como en Descargadas y se ordena numéricamente. Las columnas son Código,
  Idioma, Tamaño, Variante, Edición y Estado/acción.
- Las acciones Descargar/Descargada todavía no inician tareas desde la GUI.

### Descargadas

- `library.discover_downloads` busca carpetas de Wikipedia en la ruta elegida o reconoce si la ruta
  seleccionada ya es una de esas carpetas.
- Una edición completa requiere manifiesto legible, ZIM presente y tamaño coincidente. También se
  detectan parciales reconocibles; no se reanudan desde la GUI.
- Las columnas son Código, Idioma, Tamaño, Variante, Descarga y Estado/acción. El filtro por variante
  vuelve a mostrar `All`, `nopic` y `mini`; el tamaño y las fechas se pueden ordenar.
- Abrir inicia el servidor local en un puerto libre y abre la portada en el navegador. El servidor
  se reutiliza por archivo y se detiene al cerrar la aplicación.
- El botón Eliminar descargas está deshabilitado hasta que se implemente el borrado con confirmación.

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

1. Añadir un controlador/cola serial de descargas conectado a `download_service`, con consulta de
   tamaño exacto, límite de tamaño, progreso, verificación SHA-256 y escritura de manifiesto.
2. Reflejar los estados de cola/transferencia en ambas tablas; permitir cancelar una tarea en cola o
   activa y limpiar el parcial. Al cerrar, cancelar la activa y descartar el resto de la cola.
3. Implementar Eliminar descargas: modo de selección, confirmación con idioma/variante/ruta y borrado
   acotado a la carpeta de la Wikipedia. Habilitar el botón actualmente desactivado.
4. Conectar las acciones de catálogo a la cola y refrescar catálogo/biblioteca después de completar,
   cancelar o borrar una tarea.
5. Confirmar las arquitecturas/versiones de Windows y Linux; comprobar Tkinter y `libzim` en ambos.
6. Empaquetar y validar un ejecutable autónomo por sistema operativo, incluyendo Tcl/Tk y bibliotecas
   nativas. Revisar visualmente todas las pestañas en Linux y Windows.
7. Decidir si se retoma `crawl`: validar una descarga pequeña real, reanudación y servicio desde
   SQLite antes de volver a exponerlo.

La matriz de checks vigente está en [ROADMAP.md](ROADMAP.md); los cambios y resultados de ejecución se
registran en [WORKLOG.md](WORKLOG.md).
