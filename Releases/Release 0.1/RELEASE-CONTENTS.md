# Contenido de la release 0.1

Artefactos preparados para publicación manual. El wheel y el sdist se generaron desde una copia temporal del proyecto que excluye `sources/crawl.py`, `sources/sqlite_store.py` y sus pruebas. El árbol de desarrollo principal no se modificó para generar estos paquetes.

El archivo `.gitattributes` marca esos módulos/pruebas y esta carpeta `Releases/` con
`export-ignore`. Al crear la etiqueta después de guardar ese cambio, los archivos fuente ZIP/TAR
automáticos de GitHub también omitirán crawl y no contendrán copias anidadas de los artefactos. Al
preparar 0.2, retirar las reglas de crawl para volver a incluir el backend.

Archivos: wheel instalable, sdist, notas de versión y sumas SHA-256.
