# Ejecutable de escritorio

## Prototipo

El proyecto usa PyInstaller para crear un único archivo ejecutable de la GUI en el sistema nativo
donde se construye. El script incluye Tcl/Tk y los binarios de `libzim`; no se necesita instalar
Python para ejecutar el archivo resultante.

En Linux o Windows, activa el entorno del proyecto e instala la dependencia de empaquetado:

```bash
python -m pip install -e ".[build]"
python scripts/build_gui.py
```

El resultado aparece como `dist/download-wikipedia` en Linux o `dist/download-wikipedia.exe` en
Windows. La construcción debe hacerse en el sistema destino: un build de Linux no produce el
ejecutable de Windows.

## Builds generados

El prototipo Linux se construyó en Debian 13/WSL x86_64. El archivo de 24 MB contiene el arranque de
la GUI, Tcl/Tk y `libzim` con `libzim.so.9`; la prueba manual abrió la ventana, los enlaces y un ZIM.

El prototipo Windows se construyó en Windows 10 x64 con Python 3.14.7. El `.exe` de 28 MB contiene
Tcl/Tk, `libzim.pyd`, las DLL de ICU y ZIM, y `uuid`. Incluye los metadatos de versión, editor y
repositorio, declara conciencia de DPI y limita la GUI a una instancia para impedir que otra ventana
mantenga abierto un ZIM que se intenta borrar. Incluye el PNG de `logo/` para Tkinter y genera un
ICO multirresolución para el icono del ejecutable y la ventana. Falta probar visualmente esta build
y abrir/borrar un ZIM en Windows 10/11.

Los metadatos describen el origen del archivo, pero no son una firma digital y no verifican quién lo
publicó. SmartScreen puede seguir avisando para builds nuevos o sin firma; para mostrar un editor
verificado y aportar autenticidad hace falta firmar el `.exe` con un certificado Authenticode.
[Microsoft explica cómo funciona la reputación de SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation).

PyInstaller no empaqueta `glibc` y recomienda construir en la versión Linux más antigua que se
quiera admitir. Como punto de partida generalista, se propone construir en Ubuntu 22.04 y probar en
Ubuntu 22.04/24.04 y Debian 12/13. Esa versión mínima aún debe confirmarse antes de prometer
compatibilidad. Para Windows se instaló `libzim` 4.1.0, cuya rueda CPython ABI3 x64 funciona con el
Python 3.14.7 usado para construir este prototipo.

Un ejecutable `--onefile` extrae sus componentes a una carpeta temporal durante el arranque. El
archivo entregado es único, aunque el sistema operativo necesita esas bibliotecas para poder
cargarlas. La carpeta de datos y la configuración del usuario siguen residiendo en XDG/AppData.

PyInstaller explica la compatibilidad Linux en [Using PyInstaller: GNU/Linux](https://pyinstaller.org/en/stable/usage.html#making-gnu-linux-apps-forward-compatible).
