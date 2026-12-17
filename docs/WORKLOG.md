# Resumen de trabajo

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
