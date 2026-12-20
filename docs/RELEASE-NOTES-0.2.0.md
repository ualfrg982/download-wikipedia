# download-wikipedia 0.2.0

Versión candidata con interfaz de escritorio Tkinter para consultar el catálogo de ediciones,
descargar Wikipedias y gestionar la biblioteca local.

## Novedades

- Interfaz en inglés y español con preferencias persistentes y selector de carpeta de descargas.
- Catálogo real de ediciones Kiwix, con caché, actualización manual y nombres de idiomas localizados.
- Descargas con progreso, cola FIFO serial y cancelación; la GUI elimina los parciales cancelados.
- Biblioteca local que descubre ZIM completos, parciales y archivos sueltos, con apertura en el visor
  local y borrado seguro de los elementos seleccionados.
- Ordenación, filtros, selección múltiple y estados/acciones visibles en las listas.
- Empaquetado PyInstaller `--onefile` para Windows x86_64 y Linux x86_64.

## Requisitos y límites

- Los ejecutables incluyen Python, Tcl/Tk y `libzim`; se construyen por sistema operativo y
  arquitectura. El ejecutable Linux debe construirse sobre la distribución Linux más antigua que se
  quiera admitir, porque glibc no se incluye en el archivo.
- Plataformas objetivo de esta versión: Windows 10 x86_64 y Linux x86_64 con Ubuntu 22.04/24.04.
  Debian 13/WSL cuenta con validación manual previa. Debian 12 y Windows 11 quedan fuera del alcance
  de compatibilidad declarado para 0.2.
- Solo se permite una descarga activa; la cola no persiste al cerrar la aplicación. La GUI borra
  descargas parciales al cancelar o cerrar.
- No se incluyen imágenes. El backend `crawl` sigue aplazado a la versión 0.3.
- El código se distribuye bajo MIT; el contenido de Wikipedia conserva sus licencias y condiciones
  de atribución propias.

## Estado de publicación

Borrador de notas. Completar la sección de validación y añadir los SHA-256 cuando estén listos los
builds finales y se hayan probado en los sistemas objetivo.
