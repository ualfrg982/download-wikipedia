# Wikipedia sin conexión: plan de desarrollo

Plan por partes para un script que descargue una Wikipedia completa (idioma elegido por parámetro), la guarde en local y permita consultarla sin internet. Pensado para ejecutarse en terminal de Linux o en WSL.

---

## 0. Resumen y hallazgos clave

**Objetivo:** `wikioffline` — una herramienta de terminal que descarga una Wikipedia entera y la sirve en local, con búsqueda y enlaces internos funcionando.

**Hallazgo principal: rastrear la web con búsqueda en anchura es la forma menos eficiente de conseguir esto.** Es perfecto para aprender (grafos, colas, estado persistente) y para descargas parciales (una categoría, un tema, un radio de N enlaces), pero para la Wikipedia completa existen formas mucho mejores:

| Estrategia | Qué obtienes | Peticiones HTTP | Veredicto |
|---|---|---|---|
| **A. BFS desde la portada** | HTML de cada página alcanzable | Una por artículo (millones) | Válida para descargas parciales; mala para el total |
| **B. Enumerar títulos con la API (`list=allpages`) y descargar cada uno** | HTML de cada artículo, sin depender de enlaces | Una por artículo, más unos miles para la lista | Mejor que A, pero sigue siendo masiva |
| **C. Volcados oficiales XML (`dumps.wikimedia.org`)** | Wikitexto de todos los artículos en un archivo comprimido | Una descarga grande | Eficiente, pero el wikitexto hay que **renderizarlo** (plantillas, infoboxes…), y eso es difícil |
| **D. Archivos ZIM de Kiwix (openZIM)** | HTML ya renderizado, comprimido, con índice de búsqueda; imágenes opcionales | Una descarga grande | **La mejor opción para la Wikipedia completa** |

**Por qué importa:** Wikimedia ofrece los volcados precisamente para evitar el rastreo masivo, y un rastreo completo cuesta días o semanas (ver sección 2.2). Además, hay que ser un buen ciudadano con los servidores.

**Propuesta de arquitectura:** un único script con **dos backends intercambiables**:

- `--mode zim` (por defecto): descarga el ZIM del idioma elegido y lo sirve.
- `--mode crawl`: rastreador propio (BFS acotado o por lista de títulos) para subconjuntos, y como parte educativa del proyecto.

Así cubres las cuatro partes que planteas sin que el producto final dependa de la estrategia más lenta.

### Tamaños de referencia (orden de magnitud)

| Edición | Con imágenes (`maxi`) | Sin imágenes (`nopic`) | Solo introducciones (`mini`) |
|---|---|---|---|
| Inglesa | ≈ 111 GB (ago. 2025) | ≈ 43 GB (ago. 2025) | ≈ 11 GB (dic. 2025) |
| Española | > 25 GB según Kiwix (cifra orientativa) | ≈ 25 % de la `maxi` | ≈ 5 % de la `maxi` |

Kiwix describe así las variantes: `mini` guarda solo la introducción y el infobox de cada artículo (≈ 95 % menos espacio), `nopic` guarda artículos completos sin imágenes (≈ 75 % menos) y `maxi` es la versión completa. **Comprueba siempre los tamaños actuales** en `library.kiwix.org` o en `download.kiwix.org/zim/wikipedia/` antes de descargar: cambian con cada edición.

---

## 1. Parte 1 — Descargar una página a un archivo

### 1.1 Interfaz

```
wikidl get <URL> -o <directorio_destino>
```

Recibe la dirección y la carpeta de destino, y guarda la página como `.html`.

### 1.2 Decisiones de diseño

**Lenguaje.** Recomiendo **Python 3** con solo la librería estándar (`urllib`, `argparse`, `pathlib`): se ejecuta igual en Linux y WSL sin instalar nada. Alternativas razonables: Go o Rust (binario único, más rápido, más trabajo). C# y Java son posibles, pero son menos cómodos para un script de terminal.

**Qué descargar de cada página.** Hay tres niveles:

1. `https://es.wikipedia.org/wiki/Titulo`: la página completa con el «esqueleto» de la web (menús, cabecera, scripts). Es lo más directo, pero trae mucho ruido.
2. La API de Wikimedia que devuelve el HTML limpio del artículo (el cuerpo, sin menús). Es más ligero y más fácil de reutilizar en un visor propio. Comprueba en la documentación de Wikimedia cuál es el endpoint vigente, porque estas APIs evolucionan.
3. El wikitexto original: ocupa menos, pero obliga a renderizar.

Para esta primera parte, empieza por el nivel 1 y deja una opción `--clean` para el nivel 2.

**Nombre de archivo.** Convierte la URL en un nombre seguro: decodifica el porcentaje (`%C3%A9` → `é`), sustituye caracteres prohibidos (`/ \ : * ? " < > |`) y limita la longitud (255 bytes en la mayoría de sistemas de archivos). Para millones de archivos **no los metas todos en una carpeta**: reparte por prefijo del hash del título (`ab/cd/Titulo.html`), porque los directorios enormes degradan el rendimiento.

**Buenas prácticas con los servidores** (obligatorias si algún día haces esto a escala):

- `User-Agent` descriptivo con forma de contacto (Wikimedia pide identificar a los clientes automatizados).
- Respetar `429 Too Many Requests` y la cabecera `Retry-After`.
- Reintentos con espera exponencial y tiempo máximo (`timeout`).
- Pocas peticiones simultáneas (empieza con 1 y sube con cuidado).

### 1.3 Prototipo (solo librería estándar)

```python
#!/usr/bin/env python3
"""wikidl_get.py — descarga una URL a un archivo HTML."""
import argparse
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "WikiOffline/0.1 (proyecto educativo; contacto: tu-email@ejemplo.com)"


def fetch(url: str, retries: int = 4, timeout: int = 20) -> bytes:
    for attempt in range(retries):
        req = urllib.request.Request(
            url, headers={"User-Agent": UA, "Accept-Encoding": "identity"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(int(e.headers.get("Retry-After", 2 ** attempt)))
                continue
            raise
        except urllib.error.URLError:
            time.sleep(2 ** attempt)
    raise RuntimeError(f"No se pudo descargar {url}")


def url_to_filename(url: str) -> str:
    path = urllib.parse.urlparse(url).path            # /wiki/Alan_Turing
    title = urllib.parse.unquote(path.rsplit("/", 1)[-1]) or "index"
    safe = "".join("_" if c in '/\\:*?"<>|' else c for c in title)
    return safe[:200] + ".html"


def main() -> None:
    p = argparse.ArgumentParser(description="Descarga una página a un archivo HTML")
    p.add_argument("url")
    p.add_argument("-o", "--output-dir", default=".")
    args = p.parse_args()

    out = Path(args.output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    dest = out / url_to_filename(args.url)
    dest.write_bytes(fetch(args.url))
    print(dest)


if __name__ == "__main__":
    main()
```

Uso: `python3 wikidl_get.py https://es.wikipedia.org/wiki/Alan_Turing -o ~/wiki-test`

### 1.4 Criterios de aceptación

- Descarga una página válida y la abre un navegador (sin imágenes ni estilos, y eso está bien en esta fase).
- Falla con mensaje claro ante URL inválida, 404 o sin red.
- Reintenta ante `429/503` sin romperse.
- Funciona con títulos con acentos, espacios y caracteres especiales.

---

## 2. Parte 2 — Explorar toda la Wikipedia de un idioma

### 2.1 Estrategias en detalle

#### A. BFS desde la portada

Idea: cola de URLs, conjunto de visitadas, extraer enlaces de cada página y encolar los nuevos.

Problemas:

- **Escala:** la Wikipedia en español tiene del orden de 2 millones de artículos y la inglesa del orden de 7 millones.
- **Memoria:** el conjunto de visitadas y la cola no caben cómodamente en RAM a esa escala; necesitan estar en disco (SQLite).
- **Ruido:** los enlaces llevan a espacios de nombres que no te interesan (Especial, Discusión, Usuario, Archivo, Categoría, Plantilla…). **Los nombres cambian por idioma**, así que obténlos de la API (`action=query&meta=siteinfo&siprop=namespaces`) en lugar de escribirlos a mano.
- **Duplicados:** redirecciones, anclas (`#sección`), parámetros (`?action=…`), mayúsculas iniciales y variantes de codificación apuntan al mismo artículo. Hay que normalizar antes de comparar.
- **Cobertura:** artículos huérfanos (sin enlaces entrantes) no se alcanzan nunca.

#### B. Lista de títulos con la API

La API permite enumerar **todos los títulos** del espacio de nombres principal en bloques de hasta 500:

```
https://es.wikipedia.org/w/api.php?action=query&list=allpages&apnamespace=0&apfilterredir=nonredirects&aplimit=max&format=json
```

Se sigue el campo `continue` hasta agotar la lista. Para ≈ 2 millones de títulos son unas 4.000 peticiones: minutos de trabajo. Después se descargan los artículos uno a uno (o por lotes).

Ventajas frente a BFS: sin conjunto de visitadas, sin normalización de enlaces, cobertura completa, y reanudación trivial (guardas el último título procesado).

#### C. Volcados XML oficiales

Archivos del tipo `eswiki-latest-pages-articles-multistream.xml.bz2` en `dumps.wikimedia.org`. El formato *multistream* incluye un índice que permite leer artículos concretos sin descomprimir todo. Como referencia de escala, el volcado portugués de junio de 2025 ocupa 2,5 GB comprimido y 11 GB descomprimido. Comprueba el tamaño del español en la propia página de volcados.

El problema real es el **renderizado**: el volcado contiene wikitexto con plantillas (`{{Ficha de persona}}…`) que MediaWiki expande al mostrar la página. Con librerías como `mwparserfromhell` puedes analizar el wikitexto, pero no obtendrás el mismo resultado visual sin implementar o emular las plantillas. Existen también volcados de «HTML Enterprise» de Wikimedia con el HTML ya renderizado (compruébalo en la sección *other* de `dumps.wikimedia.org`), que evitan ese problema.

#### D. ZIM de Kiwix

El formato ZIM comprime contenido web (HTML ya renderizado), permite acceso aleatorio y búsqueda, y Kiwix publica la Wikipedia de cada idioma en tres variantes (`mini`, `nopic`, `maxi`). Los archivos se llaman, por ejemplo, `wikipedia_es_all_nopic_AAAA-MM.zim` y se descargan desde `download.kiwix.org/zim/wikipedia/`. Para el script: listar el directorio, filtrar por idioma y variante con una expresión regular y elegir la fecha más reciente.

Es la opción más eficiente porque **el trabajo de renderizado y compresión ya está hecho**, y se descarga como un único archivo reanudable (cabecera `Range`) o por torrent.

### 2.2 Estimación de tiempos de rastreo

Tiempo ≈ nº de artículos ÷ peticiones por segundo (ritmo educado):

| Edición | Artículos (orden) | A 1 petición/s | A 5 peticiones/s |
|---|---|---|---|
| Española | ≈ 2 M | ≈ 23 días | ≈ 4,6 días |
| Inglesa | ≈ 7 M | ≈ 81 días | ≈ 16 días |

A eso se suman las imágenes (cada artículo tiene varias) y los fallos y reintentos. Descargar un ZIM de decenas de GB es cuestión de horas.

### 2.3 Diseño del rastreador (modo `crawl`)

Aunque no sea el camino principal, vale la pena hacerlo bien porque habilita descargas **parciales**, que es donde sí tiene sentido:

- `--seed "Alan Turing"` + `--depth 2`: todo lo que está a 2 enlaces del artículo.
- `--category "Categoría:Informática"`: los artículos de una categoría (la API los lista con `list=categorymembers`).
- `--titles-file lista.txt`: una lista concreta.
- `--top 100000`: los N artículos más visitados, usando los datos públicos de visitas de Wikimedia. Para un uso personal suele ser un compromiso excelente entre tamaño y utilidad.

**Estado persistente en SQLite** (permite parar y reanudar):

```sql
CREATE TABLE pages (
  title    TEXT PRIMARY KEY,   -- normalizado
  state    INTEGER NOT NULL,   -- 0 pendiente, 1 en curso, 2 hecho, 3 error
  depth    INTEGER NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_state_depth ON pages(state, depth);
```

**Pseudocódigo BFS:**

```
encolar(semilla, profundidad=0)
mientras haya pendientes:
    lote = tomar_pendientes(N, ordenados por profundidad)   # esto es el BFS
    para cada título del lote (con concurrencia limitada):
        html = descargar(título)
        guardar(título, html)
        si profundidad < límite:
            para cada enlace interno de html:
                t = normalizar(enlace)        # sin #ancla ni ?query, solo /wiki/…, espacio de nombres 0
                si t no existe en pages: insertar(t, profundidad+1)
        marcar_hecho(título)
```

Detalles que conviene resolver desde el principio:

- **Normalizar:** decodificar `%XX`, cambiar `_` por espacio (o al revés, pero de forma consistente), quitar `#…` y `?…`, ignorar enlaces que no empiecen por `/wiki/`.
- **Redirecciones:** guardar el alias (`titulo_pedido → titulo_final`) para que los enlaces antiguos sigan funcionando en el visor.
- **Concurrencia:** `asyncio` + `aiohttp` (o hilos con un semáforo) con un límite bajo y *rate limiting* global.
- **Reescritura de enlaces:** al guardar, cambiar `/wiki/Titulo` por la ruta local (ver Parte 3).

### 2.4 Recomendación para la Parte 2

1. Backend por defecto: **ZIM**, porque cumple el objetivo con una descarga.
2. Mantener un backend `crawl` con enumeración por API como modo para subconjuntos.
3. Dejar el BFS puro como modo opcional (`--seed` + `--depth`) y de aprendizaje.
4. Probar siempre con una Wikipedia pequeña (por ejemplo, la edición *Simple English* o la versión `mini`) antes de lanzar algo grande.

---

## 3. Parte 3 — Visualización de lo descargado

### 3.1 Formato de almacenamiento

| Formato | Pros | Contras |
|---|---|---|
| **Un `.html` por artículo en carpetas** | Trivial, abre en cualquier navegador | Millones de archivos: copiar, hacer copia de seguridad y listar es lentísimo; desperdicia espacio por bloques de disco |
| **SQLite** (`título`, `html` comprimido con zlib/zstd) | Un solo archivo, acceso aleatorio rápido, transaccional, fácil de indexar con FTS5 | Hay que escribir el servidor/visor |
| **ZIM** | Compacto, estándar, ya tiene visor (Kiwix), búsqueda incluida | Solo lectura; generarlo desde cero es más trabajo |

**Recomendación:** si el backend es `zim`, guardar el ZIM tal cual. Si es `crawl`, guardar en **SQLite con HTML comprimido**. La carpeta de `.html` sirve únicamente para el prototipo de la Parte 1.

### 3.2 Opciones de visor

1. **Kiwix (`kiwix-serve` o Kiwix Desktop).** Sin desarrollo propio. Sirve el ZIM en `http://localhost:PUERTO`, con búsqueda y enlaces internos funcionando. Es el punto de partida más sensato y sirve de referencia de calidad.
2. **Servidor local propio + navegador.** Un servidor pequeño (Python con `http.server`, Flask o FastAPI) que sirve las páginas desde SQLite o el ZIM (con la librería `libzim`). Mantiene la URL con la misma estructura que Wikipedia (`/es/wiki/Titulo`), por lo que **los enlaces internos funcionan sin reescribirlos**. En WSL2 basta con abrir `localhost:PUERTO` desde el navegador de Windows.
3. **Aplicación de escritorio** (Electron, Tauri, Qt…, o una app propia en C#/Java). Aporta una experiencia pulida, pero casi todo lo que ofrece ya lo da la opción 2 con un navegador. Déjala para el final, si compensa.

**Recomendación:** empezar con 1 (para tener un visor desde el primer día), construir 2 como visor propio, y valorar 3 solo si hay motivo.

### 3.3 Enlaces y búsqueda

**Enlaces internos.** Con servidor propio y rutas `/es/wiki/<Titulo>`, los enlaces de Wikipedia funcionan casi tal cual. Casos a tratar:

- Artículo no descargado (modo parcial): mostrar una página «no disponible sin conexión» con un enlace al original.
- Enlaces externos: marcarlos visualmente como «requiere conexión».
- Redirecciones: resolverlas con la tabla de alias.
- Enlaces a otros idiomas (interlanguage): ocultarlos o dejarlos como externos.

**Búsqueda.**

- *Por título (prefijo/autocompletar):* barata y muy útil. Basta un índice sobre la columna de títulos.
- *Texto completo:* SQLite FTS5 (el índice puede ser casi tan grande como el propio texto) o el índice que ya trae el ZIM.

Empieza con búsqueda por título y añade texto completo como opción (`--index fulltext`).

**Estilos.** Las páginas de Wikipedia cargan CSS y JavaScript desde el propio sitio. Hay que guardar esas hojas de estilo **una sola vez** (no por artículo) y referenciarlas localmente. El ZIM ya lo resuelve.

### 3.4 ¿Descargar imágenes?

Las imágenes dominan el tamaño: pasar de `maxi` a `nopic` ahorra alrededor del 75 % según Kiwix (en inglés, de ≈ 111 GB a ≈ 43 GB en los datos de referencia).

Propuesta de parámetro `--images`:

| Valor | Qué hace | Coste |
|---|---|---|
| `none` (por defecto) | Sin imágenes; marcador de posición con el texto alternativo | El más pequeño |
| `thumb` | Miniaturas redimensionadas y recomprimidas (WebP, ancho máximo ≈ 320 px) | Intermedio; con el rastreador propio exige procesado de imagen |
| `full` | Imágenes tal como las sirve Wikipedia | Muy grande |

Con el backend ZIM, la elección equivale a elegir `nopic` o `maxi`. Dos cosas a tener en cuenta con las imágenes: (1) las licencias de cada imagen son individuales, y (2) las fórmulas matemáticas y algunos iconos también son imágenes, así que `none` puede dejar huecos en artículos técnicos.

**Regla práctica para decidir:** con menos de 50 GB libres, `nopic` (o `mini`) en el idioma elegido; con más de 150 GB libres, se puede plantear `maxi` en inglés.

### 3.5 Recomendación para la Parte 3

Almacenamiento: ZIM (modo `zim`) o SQLite comprimido (modo `crawl`). Visor: `kiwix-serve` primero, luego servidor propio con búsqueda por título. Imágenes: `none` por defecto, opción `full` para quien tenga espacio.

---

## 4. Parte 4 — Script final unificado

### 4.1 Interfaz de línea de comandos

```
wikioffline download --lang es --dest ~/wiki [--mode zim|crawl] [--flavor mini|nopic|maxi]
                     [--images none|thumb|full] [--seed T --depth N | --category C | --top N]
wikioffline serve    --dest ~/wiki --lang es [--port 8080]
wikioffline get      <URL> -o <dir>          # Parte 1 como subcomando
wikioffline info     --lang es               # tamaños estimados y versión disponible
```

Un único archivo ejecutable (`wikioffline.py`) con subcomandos de `argparse`. Para repartirlo: `pipx`, `zipapp` o PyInstaller.

### 4.2 Flujo del subcomando `download`

1. Validar parámetros (idioma, destino, variante).
2. **Comprobar el espacio libre** (`shutil.disk_usage`) frente al tamaño estimado y avisar antes de empezar.
3. Elegir backend:
   - `zim`: localizar el archivo más reciente en el directorio de Kiwix, descargarlo con **reanudación** (`Range`), verificar la suma de comprobación.
   - `crawl`: enumerar títulos o hacer BFS según los parámetros, descargar con concurrencia limitada y estado en SQLite.
4. Mostrar progreso (bytes o artículos, velocidad, tiempo restante) y registrar en un log.
5. Al terminar, escribir un `manifest.json` (idioma, variante, fecha, versión de la herramienta) para que `serve` sepa qué hay.

### 4.3 Estructura del proyecto

```
wikioffline/
├── wikioffline.py            # punto de entrada y subcomandos (o paquete wikioffline/)
├── fetch.py                  # Parte 1: HTTP, reintentos, User-Agent
├── sources/
│   ├── zim.py                # descarga y verificación de ZIM
│   └── crawl.py              # enumeración por API / BFS
├── store/
│   ├── sqlite_store.py       # almacenamiento comprimido + FTS5
│   └── zim_store.py          # lectura de ZIM (libzim)
├── serve.py                  # Parte 3: servidor local + búsqueda
├── tests/
└── README.md
```

### 4.4 Consideraciones para Linux y WSL

- **Guarda los datos dentro del sistema de archivos de Linux** (`~/wiki`), no en `/mnt/c/...`: el acceso a unidades de Windows desde WSL es bastante más lento, y con millones de archivos se nota mucho.
- WSL2 usa un disco virtual: asegúrate de que hay espacio en la unidad de Windows que lo aloja.
- Si se usa un visor en navegador, `localhost:PUERTO` en WSL2 suele ser accesible desde Windows.
- Desarrolla y prueba en Linux y haz una pasada final de pruebas en WSL antes de dar el producto por cerrado.

### 4.5 Robustez

- **Reanudación** en todos los modos (ZIM por `Range`, crawl por estado en SQLite).
- **Idempotencia:** volver a lanzar el comando continúa, no repite.
- **Verificación de integridad** (suma de comprobación) y mensajes de error accionables.
- **Pruebas** con una edición pequeña antes de lanzar el idioma completo.
- **Actualizaciones:** `wikioffline update` que compare la fecha del manifiesto con la última disponible.

### 4.6 Licencias y atribución

El texto de Wikipedia se publica bajo licencia **CC BY-SA 4.0**; las imágenes tienen licencias individuales. Para uso personal sin conexión no hay problema, pero si redistribuyes la herramienta o los datos conviene conservar la atribución (enlace al artículo original e historial) y respetar la misma licencia.

---

## 5. Plan de trabajo por fases

- [ ] **Fase 1 — Parte 1:** `wikidl get` con reintentos, User-Agent y nombres seguros. *Hecho cuando:* guarda cualquier artículo y lo abre un navegador.
- [ ] **Fase 2a — ZIM:** descubrir y descargar el ZIM de un idioma con reanudación y verificación. Probar con una variante `mini` (pequeña).
- [ ] **Fase 2b — Visor básico:** servir el ZIM con `kiwix-serve` y comprobar búsqueda y enlaces.
- [ ] **Fase 3 — Enumeración por API:** lista completa de títulos de un idioma con paginación (`continue`).
- [ ] **Fase 4 — Crawler acotado:** descarga de una lista de títulos, de una categoría o de un BFS con profundidad, con estado en SQLite.
- [ ] **Fase 5 — Almacén propio:** SQLite con HTML comprimido y búsqueda por título.
- [ ] **Fase 6 — Servidor propio:** rutas `/es/wiki/<Titulo>`, redirecciones y página de «no disponible».
- [ ] **Fase 7 — Imágenes:** parámetro `--images` y medición del tamaño real con una muestra.
- [ ] **Fase 8 — Unificación:** subcomandos, `manifest.json`, comprobación de espacio, README, pruebas en WSL.
- [ ] **Fase 9 (opcional):** aplicación de escritorio.

---

## 6. Decisiones pendientes

1. **Lenguaje del script:** ¿Python (recomendado) u otro?
2. **¿El ZIM como backend por defecto?** Es lo que más recomiendo, aunque el reto de programación se concentre en el visor y en el modo `crawl`.
3. **Idiomas objetivo:** ¿solo uno por instalación o varios a la vez?
4. **Imágenes:** ¿`none` por defecto y `full` opcional, o hace falta `thumb`?
5. **Visor final:** ¿navegador con servidor local, o aplicación de escritorio?
6. **Espacio disponible** para fijar las variantes que se ofrecen por defecto.

---

## 7. Fuentes consultadas

- Kiwix, preguntas frecuentes sobre las variantes `mini`, `nopic` y `maxi`: `get.kiwix.org/en/faq/`
- Kiwix Browser, tamaños aproximados de las ediciones con imágenes: `browser-extension.kiwix.org`
- Listados de espejos de Kiwix con tamaños de ZIM (2025): `ftp.fau.de` y `ftp.nl.freebsd.org/kiwix/zim/`
- Torrents de volcados de Wikimedia, ejemplo del tamaño del volcado portugués: `meta.wikimedia.org/wiki/Data_dump_torrents`
- Wikipedia, «Database download» (volcados oficiales): `en.wikipedia.org/wiki/Wikipedia:Database_download`

> Las cifras de tamaño y de artículos son **órdenes de magnitud** de ediciones recientes. Compruébalas en las fuentes oficiales antes de planificar espacio o tiempo.
