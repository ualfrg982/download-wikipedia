# Diseño

## Decisiones

| Tema | Decisión |
|---|---|
| Lenguaje | Python ≥ 3.11 (lo exige `libzim`) |
| Contenido | Un idioma por ejecución (`--lang`) |
| Imágenes | No se descargan. Variantes `nopic` (por defecto) y `mini` |
| Tamaño | Máximo 100 GB (`--max-size-gb`) |
| Salida | Carpeta `WIKIPEDIA_<IDIOMA>_<VARIANTE>` con el `.zim` y `manifest.json` |
| Visor | Servidor local en `127.0.0.1` + navegador |
| Kiwix | No se usa su aplicación. Solo se descarga el archivo `.zim` y se lee con `libzim` |
| Comando | `download-wikipedia` |

## ¿Por qué ZIM y no rastrear la web?

Rastrear con BFS desde la portada supone millones de peticiones (semanas de ejecución) y a
Wikimedia le gustan poco los rastreos masivos. Un ZIM ya contiene el HTML renderizado, comprimido
y con índice de búsqueda, y se baja como un único archivo reanudable. Análisis completo en
`PLAN-inicial.md`.

## Carpeta de salida

```
WIKIPEDIA_ES_nopic/
├── wikipedia_es_all_nopic_AAAA-MM.zim
└── manifest.json
```

No se comprime la carpeta en un archivo adicional: el ZIM ya está comprimido, así que un `.tar.gz`
o `.zip` no ahorraría espacio y complicaría el acceso aleatorio. Si se quiere empaquetar para
mover la carpeta, basta un `tar` sin compresión.

## Descarga

1. Lista `download.kiwix.org/zim/wikipedia/`, filtra por idioma y variante y elige la edición más reciente.
2. `HEAD` para conocer el tamaño; comprueba el límite de 100 GB y el espacio libre.
3. Descarga a `*.zim.part` con `Range` (reanudable) y reintentos.
4. Verifica SHA-256 si existe `<archivo>.sha256`; renombra a `.zim`; escribe `manifest.json`.

En los nombres de Kiwix, Simple English usa el código `en-simple` (con guion): por ejemplo,
`wikipedia_en-simple_all_mini_AAAA-MM.zim`. La opción de CLI sigue siendo `--lang simple` y la
carpeta de salida `WIKIPEDIA_SIMPLE`.

## Visor

`/` es una página con barra superior fija (inicio, atrás, adelante, aleatorio, buscador con
autocompletado) y un `iframe` con el contenido. La URL del navegador refleja el artículo actual
(`#/wiki/...`). El contenido se sirve en `/wiki/<ruta del ZIM>`, así los enlaces relativos de los
artículos funcionan sin reescribirlos. Búsqueda: sugerencias por título + texto completo si el
ZIM trae índice.
