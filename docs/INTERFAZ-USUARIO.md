# Interfaz de escritorio

## Objetivo

Añadir una aplicación de escritorio con Tkinter para consultar el catálogo, descargar y administrar
ZIM, y abrir una Wikipedia descargada en el visor local. Debe funcionar en Linux y Windows, admitir
inglés y español en toda la interfaz, y dejar preparada la traducción a otros idiomas.

Este documento define la propuesta de interfaz, el trabajo previo y las decisiones que faltan antes
de desarrollar la aplicación completa.

## Propuesta de ventana

La ventana tendrá tres pestañas superiores: **Intro**, **Wikipedias** y **Descargadas**. Los textos,
mensajes, nombres de estados y formatos de fecha usarán el idioma elegido en Intro. El idioma inicial
será inglés. La primera versión incluirá `en` y `es`; las traducciones se guardarán separadas de la
lógica para añadir otras sin duplicar comportamiento.

### Intro

- Selector de idioma de la aplicación (`English` / `Español`), inicialmente `English`.
- Campo de la carpeta de descarga con botón **Examinar…**. La selección se guarda entre ejecuciones.
- Descripción breve del programa y pasos para consultar, descargar y abrir una Wikipedia.
- Acceso a la lista de descargas en curso y a ayuda sobre espacio necesario.

### Wikipedias

Una tabla ordenable mostrará una fila por idioma y la edición disponible. Columnas propuestas:

| Columna | Contenido |
|---|---|
| Código | Insignia pequeña, por ejemplo `ES` o `EN`; no se requieren banderas nacionales. |
| Idioma | Nombre localizado según el idioma de la aplicación. |
| Tamaño | Tamaño remoto de la edición elegida. |
| Edición | Fecha de edición publicada, normalmente `AAAA-MM`. |
| Variante | `nopic` o `mini`. |
| Estado / acción | **Descargar**, **Descargando…** o **Descargado**. |

La pestaña tendrá un selector de variante y un botón para refrescar el catálogo. Se podrá ordenar por
cualquiera de las columnas, incluido el estado. Al pulsar una fila que ya está descargándose o
descargada se abrirá **Descargadas** y se seleccionará esa fila.

La descarga respetará el límite actual de 100 GB por archivo. Si una edición excede ese límite,
la fila explicará el motivo y no ofrecerá iniciar la descarga.

El texto **fecha de creación** se interpreta aquí como fecha de edición del ZIM. Conviene mostrarla
como **Edición**: no es necesariamente la fecha en que Kiwix creó o terminó de publicar el archivo.

### Descargadas

La tabla mostrará las carpetas y tareas de la ubicación configurada. Columnas propuestas:

| Columna | Contenido |
|---|---|
| Código e idioma | Código y nombre localizado. |
| Variante | `nopic` o `mini`. |
| Tamaño | Tamaño transferido y total, por ejemplo `11.4 GB / 27.0 GB`. |
| Descarga | Fecha local de finalización, tomada de `manifest.json`; vacía si no terminó. |
| Estado / acción | Porcentaje mientras descarga; **Abrir** cuando está lista. |

**Abrir** iniciará el servidor local para esa Wikipedia y abrirá su portada en el navegador. Si hay
una descarga activa, **Descargando…** lleva a esta pestaña y permite ver el progreso.

Un botón **Eliminar** activará el modo de selección: las filas completadas ofrecerán **Eliminar** y
las activas **Cancelar**. Eliminar pedirá confirmación y borrará el ZIM y su manifiesto de esa fila.
Cancelar detendrá la transferencia y borrará el `.part`, como solicita la propuesta. La confirmación
debe identificar claramente idioma, variante y ruta antes de borrar.

## Comportamiento y estados

La GUI debe distinguir estos estados internos, aunque la primera versión muestre menos etiquetas:

1. **Disponible**: existe edición remota y no hay descarga completa o activa.
2. **Descargando**: hay una tarea activa con bytes recibidos y total conocido o desconocido.
3. **Descarga interrumpida**: hay un `.part` reanudable, por ejemplo después de cerrar la ventana.
4. **Descargada**: existe el `.zim` indicado en el manifiesto y se terminó la verificación.
5. **Error**: la tarea falló; se conserva un mensaje accionable y se permite reintentar.

La GUI ejecutará red, disco, `libzim` y servidor fuera del hilo de Tkinter. Los trabajadores enviarán
eventos a una cola; el hilo de la interfaz los leerá con `after()`. Así la ventana puede redibujarse,
ordenar tablas y responder a Cancelar durante una descarga. Ningún trabajador actualizará widgets
directamente.

Al cerrar la ventana con tareas activas se debe preguntar si se desea cerrar. Recomendación inicial:
cerrar detiene la tarea y conserva el `.part` para reanudarla al abrir de nuevo; el botón **Cancelar**
de la fila elimina el parcial. Esta distinción requiere confirmación de producto.

El botón **Abrir** no debe bloquear Tkinter. La aplicación arrancará el visor local asociado a la
Wikipedia seleccionada, esperará a que escuche en `127.0.0.1` y después abrirá el navegador. Debe
reutilizar un servidor activo para esa edición o elegir un puerto libre y mostrar una explicación si
el navegador no se puede abrir.

## Datos y servicios que necesita la GUI

- **Catálogo global**: actualmente `sources/zim.py` encuentra la edición de un idioma a la vez. La
  GUI requiere un servicio de catálogo que enumere idiomas y variantes disponibles, encuentre la
  última edición y ofrezca nombre localizado, fecha, URL y tamaño. Debe cachear el resultado y limitar
  las solicitudes a Kiwix al refrescar; no conviene lanzar un `HEAD` simultáneo por cada fila.
- **Nombres de idiomas**: el catálogo ZIM usa códigos como `en-simple`, pero el usuario trabaja con
  códigos de Wikipedia como `simple`. Hace falta una tabla de códigos y nombres ingleses/españoles,
  con una estrategia de actualización y una presentación útil si falta una traducción.
- **Trabajador de descarga**: extraer el proceso de `cmd_download` a una función reutilizable que
  informe progreso estructurado, errores, tamaño y fin. Añadir cancelación cooperativa a
  `fetch.download_file`; el CLI puede seguir mostrando el progreso en terminal y la GUI consumir
  esos mismos eventos.
- **Descubrimiento local**: enumerar carpetas `WIKIPEDIA_*`, leer manifiestos, detectar archivos
  completos y parciales, y actualizar filas después de una descarga o eliminación.
- **Configuración**: persistir idioma de interfaz y carpeta de destino en la ubicación de
  configuración apropiada de cada sistema, no en el directorio de trabajo.

Las tablas de `ttk.Treeview` no contienen botones reales en las celdas. La implementación puede
usar una columna de acción que responda al clic y cambie su texto según el estado, o una lista de
filas compuestas por widgets. Para cientos de idiomas, `Treeview` con ordenación y acciones por celda
será más sencillo y eficiente; debe probarse el comportamiento en Linux y Windows.

## Distribución y compatibilidad

Tkinter es parte de la biblioteca estándar de Python y está disponible en Windows y en la mayoría de
plataformas Unix. En Linux puede faltar el paquete Tcl/Tk del sistema; el instalador debe detectarlo
y explicar cómo instalarlo. `python -m tkinter` sirve como comprobación rápida de la instalación
local ([documentación oficial de Tkinter](https://docs.python.org/3/library/tkinter.html)).

`libzim` publica wheels oficiales para Windows x64 además de Linux, pero los binarios, DLL y versiones
de Python admitidas deben comprobarse en cada entorno objetivo ([PyPI de libzim](https://pypi.org/project/libzim/)).
La aplicación se debe probar al menos en Linux x64 y Windows x64 con la versión de Python escogida.

El requisito de escritorio implica una entrada `.desktop` en Linux y un `.exe`/acceso directo en
Windows. Está pendiente decidir si esos lanzadores invocarán una instalación de Python ya existente
o si distribuirán una aplicación autónoma con Python y dependencias incluidas. Recomiendo probar
primero la instalación normal y después empaquetar cada sistema por separado con PyInstaller; no es
un compilador cruzado ([manual de PyInstaller](https://www.pyinstaller.org/en/stable/)). La carpeta
de datos y los ZIM permanecerán fuera del ejecutable.

## Decisiones pendientes

Se proponen estos valores por defecto para desbloquear la implementación:

1. **Variante:** una fila por idioma y un selector global `nopic` / `mini` en Wikipedias. `nopic`
   será el valor inicial. Así no se duplican todas las filas; cambiar variante refresca tamaños y
   estado de descarga.
2. **Descargas simultáneas:** una descarga activa a la vez en la primera versión. Se evita saturar
   la red y se simplifican cancelación y uso de espacio; una cola puede añadirse después.
3. **Cierre con descarga activa:** cerrar detiene la tarea pero conserva el parcial; Cancelar desde
   la tabla elimina el parcial. Se permite reanudarlo al iniciar de nuevo.
4. **Catálogo no disponible:** mostrar la última copia cacheada con fecha de actualización y ofrecer
   reintentar; sin cache, mostrar un error claro sin cerrar la aplicación.
5. **Descargas externas a la GUI:** tratarlas como descargadas solo si hay `.zim` válido y
   manifiesto legible; permitir refrescar la lista después de una descarga hecha por CLI.
6. **Eliminar:** eliminar únicamente los archivos de la carpeta de esa Wikipedia, no la carpeta de
   destino completa ni otros idiomas.
7. **Ejecutable de escritorio:** confirmar si el acceso directo requiere Python instalado o si la
   primera entrega debe incluir un `.exe`/binario autónomo.

Estas propuestas deben confirmarse, especialmente variante, descargas simultáneas y cierre durante
una descarga, antes de fijar la API interna de la GUI.

## Valoración y plan recomendado

**Tkinter es viable; empezar ya la GUI completa todavía no es lo más oportuno.** El proyecto sí puede
comenzar el trabajo de base y un prototipo estático, pero la pestaña principal depende de un catálogo
global y la UI de descarga depende de progreso/cancelación reutilizables. Implementar los widgets
antes de esos servicios llevaría a acoplar la GUI al CLI o a rehacer la tabla al introducir estados.

Orden recomendado:

1. Acordar las decisiones de la sección anterior y los sistemas/versiones objetivo.
2. Diseñar y probar el catálogo global, caché y traducción de nombres de idiomas.
3. Extraer servicio de descarga con progreso estructurado, cancelación y reanudación; añadir pruebas
   para cancelación y preservación/eliminación del `.part`.
4. Añadir descubrimiento de descargas y configuración de la aplicación.
5. Crear prototipo Tkinter de las tres pestañas con datos sintéticos, selector de idioma/ruta y
   ordenación, sin conectar todavía descargas reales.
6. Conectar catálogo, tareas, apertura del visor y eliminación con pruebas de interfaz y servicio.
7. Probar en Linux y Windows; luego preparar los lanzadores de escritorio o paquetes autónomos.

Las tareas técnicas de fase 2 que necesitan una descarga grande (`es nopic`) pueden seguir aplazadas:
no son requisito para diseñar la GUI. Sí hace falta verificar que las instalaciones de Linux y
Windows puedan instalar `libzim` y Tkinter antes de publicar ejecutables.
