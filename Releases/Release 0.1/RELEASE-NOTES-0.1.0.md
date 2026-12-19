# download-wikipedia 0.1.0

Primera versión preparada para probar descargas de Wikipedia sin imágenes y consultarlas sin
conexión desde un navegador.

## Incluye

- Descargas ZIM por idioma, con variantes `nopic` y `mini`, reanudación, verificación SHA-256 y
  límite configurable de tamaño.
- Visor local con enlaces internos, búsqueda, paginación, fecha de la copia y acceso opcional a la
  página actual en Wikipedia cuando hay conexión.
- Comando `update` para descargar una edición nueva sin borrar la anterior.
- Instalación como herramienta de terminal con `pipx` y licencia MIT para el código del proyecto.

## Requisitos y límites

- Python 3.11 o posterior y `libzim` para leer archivos ZIM.
- Se descarga un idioma por ejecución. Los ZIM no incluyen imágenes; la variante `mini` contiene
  introducciones y `nopic` ofrece artículos completos sin imágenes.
- El backend `crawl` queda aplazado y no forma parte de esta versión. Se evaluará para una versión
  posterior después de validar la descarga y el visor con contenido real.
- La licencia MIT cubre el código del proyecto. El contenido de Wikipedia conserva sus propias
  licencias y condiciones de atribución.

## Verificación de esta preparación

- Suite local: `76 passed`, con un espejo HTTP local y un ZIM sintético, sin usar internet.
- `download-wikipedia doctor`: Python 3.13.5 y `libzim` 4.1.0 detectados.
- GitHub Actions pasó en Ubuntu 22.04/24.04 y Python 3.11/3.13.
- Los artefactos de esta release se construyen desde una copia preparada que omite los módulos y
  pruebas del backend aplazado `crawl`; el árbol de desarrollo permanece intacto.
