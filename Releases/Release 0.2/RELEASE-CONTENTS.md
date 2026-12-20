# Contenido de la release 0.2.0

## Aplicaciones autónomas

- `download-wikipedia-windows-x86_64.exe`: ejecutable Windows x86_64, construido de forma nativa
  en Windows 10.
- `download-wikipedia-linux-x86_64`: ejecutable Linux x86_64, construido en Ubuntu 22.04.

Los ejecutables incluyen Python, Tcl/Tk y `libzim`; no requieren una instalación de Python. El
binario Linux se construye en Ubuntu 22.04 para mantener compatibilidad con la glibc de esa base.

## Paquetes Python

- `download_wikipedia-0.2.0-py3-none-any.whl`: wheel universal.
- `download_wikipedia-0.2.0.tar.gz`: distribución fuente.

Los paquetes Python mantienen disponibles la CLI y la GUI instalable. La GUI necesita Tkinter en
el sistema; los ejecutables autónomos ya incluyen Tcl/Tk.

## Documentación y verificación

- `RELEASE-NOTES-0.2.0.md`: notas de versión.
- `dw-screenshot.png`: captura de la ventana.
- `SHA256SUMS`: sumas SHA-256 de los artefactos distribuidos.

La matriz declarada para 0.2 es Windows 10 x86_64 y Ubuntu 22.04/24.04 x86_64; Debian 13/WSL tiene
validación manual previa. Debian 12 y Windows 11 quedan fuera de esta release. La prueba final de
apertura de los ejecutables en Windows 10 y Ubuntu 22.04/24.04 debe confirmarse antes de publicar.
