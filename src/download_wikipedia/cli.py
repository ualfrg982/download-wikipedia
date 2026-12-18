"""Interfaz de línea de comandos: download-wikipedia {download,serve,info,update,get,doctor}."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from . import __version__, fetch
from .manifest import Manifest, read_manifest, write_manifest
from .naming import normalize_lang, output_name
from .sources import zim

GB = 1024**3
DEFAULT_MAX_GB = 100


def _err(msg: str) -> int:
    print(f"Error: {msg}", file=sys.stderr)
    return 1


def _fmt_gb(n: int | None) -> str:
    return f"{n / GB:.1f} GB" if n else "tamaño desconocido"


# -- download ---------------------------------------------------------------
def cmd_download(args: argparse.Namespace) -> int:
    try:
        lang = normalize_lang(args.lang)
    except ValueError as e:
        return _err(str(e))

    if args.mode != "crawl" and (args.category or args.depth is not None):
        return _err("--category y --depth solo se pueden usar junto con --mode crawl.")
    if not args.category and args.depth is not None:
        return _err("--depth requiere al menos una opción --category.")

    if args.mode == "crawl":
        from .sources import crawl

        crawl_folder = Path(args.dest).expanduser().resolve() / output_name(lang)
        database = crawl_folder / "crawl.sqlite3"
        print(f"Idioma:    {lang}")
        print(f"Destino:   {database}")
        if args.category:
            print(f"Categorías: {', '.join(args.category)} (profundidad: {args.depth if args.depth is not None else 1})")
        else:
            print("Categorías: todas las páginas del espacio principal")
        print("Modo:      crawl (HTML renderizado por la API de Wikipedia)")
        if args.dry_run:
            print("(--dry-run: no se contacta la API ni se crea la base de datos)")
            return 0
        if not args.yes and sys.stdin.isatty():
            if input("Se enumerarán y descargarán los artículos disponibles. ¿Continuar? [s/N] ").strip().lower() not in ("s", "si", "sí", "y", "yes"):
                print("Cancelado.")
                return 0

        crawl_folder.mkdir(parents=True, exist_ok=True)

        def show_progress(done: int, total: int) -> None:
            print(f"\rPáginas procesadas: {done}/{total}", end="", flush=True)

        try:
            result = crawl.run(
                lang, database, progress=show_progress,
                categories=args.category, depth=args.depth if args.depth is not None else 1,
            )
        except (ValueError, RuntimeError, OSError) as e:
            print(file=sys.stderr)
            return _err(str(e))
        if result.total:
            print()
        print(f"Descargadas: {result.downloaded}; con error: {result.failed}.")
        if result.failed:
            print("Vuelve a ejecutar el mismo comando para reintentar las páginas fallidas.", file=sys.stderr)
            return 1
        print(f"\nListo: {crawl_folder}\nPara consultarla:  download-wikipedia serve {crawl_folder}")
        return 0

    dest = Path(args.dest).expanduser().resolve()
    folder = dest / output_name(lang)
    try:
        release = zim.find_release(lang, args.flavor, args.base_url)
    except (LookupError, RuntimeError, OSError) as e:
        return _err(str(e))

    size = fetch.remote_size(release.url)
    print(f"Idioma:    {lang}  ->  carpeta {folder}")
    print(f"Variante:  {args.flavor} (sin imágenes)")
    print(f"Edición:   {release.date}  ({release.filename})")
    print(f"Tamaño:    {_fmt_gb(size)}  (límite configurado: {args.max_size_gb} GB)")

    if size and size > args.max_size_gb * GB:
        return _err(f"El archivo ({_fmt_gb(size)}) supera el límite de {args.max_size_gb} GB. Prueba --flavor mini o sube --max-size-gb.")

    dest.mkdir(parents=True, exist_ok=True)
    part = folder / (release.filename + ".part")
    already = part.stat().st_size if part.exists() else 0
    if size:
        needed = int((size - already) * 1.02)
        free = shutil.disk_usage(dest).free
        if needed > free:
            return _err(f"Espacio insuficiente en {dest}: hacen falta ~{_fmt_gb(needed)} y hay {_fmt_gb(free)} libres.")

    if args.dry_run:
        print("(--dry-run: no se descarga nada)")
        return 0
    if not args.yes and sys.stdin.isatty():
        if input("¿Descargar ahora? [s/N] ").strip().lower() not in ("s", "si", "sí", "y", "yes"):
            print("Cancelado.")
            return 0

    folder.mkdir(parents=True, exist_ok=True)
    try:
        path, verified = zim.download_release(release, folder, size)
    except (RuntimeError, OSError) as e:
        return _err(f"{e}\nVuelve a ejecutar el mismo comando para reanudar.")
    if not verified:
        print("Aviso: no se encontró suma SHA-256 publicada; no se pudo verificar la integridad.", file=sys.stderr)

    write_manifest(
        folder,
        Manifest(
            lang=lang, flavor=args.flavor, zim_file=path.name, source_url=release.url,
            release_date=release.date, size_bytes=path.stat().st_size, sha256_verified=verified,
        ),
    )
    print(f"\nListo: {folder}\nPara consultarla:  download-wikipedia serve {folder}")
    return 0


# -- serve ------------------------------------------------------------------
def _find_zim(target: Path) -> Path | None:
    if target.is_file():
        return target if target.suffix.lower() in {".zim", ".sqlite", ".sqlite3", ".db"} else None
    if target.is_dir():
        manifest = read_manifest(target)
        if manifest and (target / manifest["zim_file"]).is_file():
            return target / manifest["zim_file"]
        found = sorted(target.glob("*.zim"))
        if found:
            return found[0]
        for name in ("crawl.sqlite3", "crawl.sqlite", "crawl.db"):
            database = target / name
            if database.is_file():
                return database
    return None


def cmd_serve(args: argparse.Namespace) -> int:
    zim_path = _find_zim(Path(args.path).expanduser())
    if zim_path is None:
        return _err(f"No encuentro ningún .zim ni base crawl en {args.path}. Pasa la carpeta WIKIPEDIA_XX o un archivo compatible.")
    from .server import serve_forever

    try:
        serve_forever(zim_path, args.host, args.port, open_browser=args.open)
    except (RuntimeError, OSError) as e:
        return _err(str(e))
    return 0


# -- info / get / doctor ----------------------------------------------------
def cmd_info(args: argparse.Namespace) -> int:
    try:
        lang = normalize_lang(args.lang)
        release = zim.find_release(lang, args.flavor, args.base_url)
    except (ValueError, LookupError, RuntimeError, OSError) as e:
        return _err(str(e))
    size = fetch.remote_size(release.url)
    fits = "sí" if size and size <= args.max_size_gb * GB else ("no" if size else "?")
    print(f"{release.filename}\n  edición {release.date} · {_fmt_gb(size)} · cabe en {args.max_size_gb} GB: {fits}\n  {release.url}")
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    folder = Path(args.path).expanduser().resolve()
    try:
        manifest_data = read_manifest(folder)
    except (OSError, ValueError) as e:
        return _err(f"No se puede leer manifest.json en {folder}: {e}")
    if not isinstance(manifest_data, dict):
        return _err(f"No encuentro manifest.json en {folder}. Pasa una carpeta WIKIPEDIA_XX descargada.")

    try:
        raw_lang = manifest_data["lang"]
        if not isinstance(raw_lang, str):
            raise ValueError("El campo lang del manifiesto no es válido.")
        lang = normalize_lang(raw_lang)
        flavor = manifest_data["flavor"]
        current_date = manifest_data["release_date"]
        current_file = manifest_data["zim_file"]
        if not all(isinstance(value, str) and value for value in (flavor, current_date, current_file)):
            raise ValueError("El manifiesto no contiene variante, edición y nombre de archivo válidos.")
        release = zim.find_release(lang, flavor, args.base_url)
    except (KeyError, ValueError, LookupError, RuntimeError, OSError) as e:
        return _err(f"No se pudo comprobar la actualización: {e}")

    print(f"Idioma: {lang} · variante: {flavor}")
    print(f"Edición instalada: {current_date}")
    print(f"Última edición:    {release.date} ({release.filename})")
    if release.date <= current_date:
        if not (folder / current_file).is_file():
            return _err(f"El manifiesto apunta a un archivo que no existe: {folder / current_file}")
        print("La Wikipedia ya está actualizada.")
        return 0

    size = fetch.remote_size(release.url)
    print(f"Tamaño: {_fmt_gb(size)} · límite: {args.max_size_gb} GB")
    if size and size > args.max_size_gb * GB:
        return _err(f"El archivo ({_fmt_gb(size)}) supera el límite de {args.max_size_gb} GB.")

    destination = folder / release.filename
    part = destination.with_name(destination.name + ".part")
    already = part.stat().st_size if part.exists() else 0
    destination_complete = destination.is_file() and (size is None or destination.stat().st_size == size)
    if size and not destination_complete:
        needed = max(0, int((size - already) * 1.02))
        free = shutil.disk_usage(folder).free
        if needed > free:
            return _err(f"Espacio insuficiente en {folder}: hacen falta ~{_fmt_gb(needed)} y hay {_fmt_gb(free)} libres.")

    if args.dry_run:
        print("(--dry-run: no se descarga nada)")
        return 0
    if not args.yes and sys.stdin.isatty():
        if input("¿Descargar la nueva edición? [s/N] ").strip().lower() not in ("s", "si", "sí", "y", "yes"):
            print("Cancelado.")
            return 0

    try:
        path, verified = zim.download_release(release, folder, size)
    except (RuntimeError, OSError) as e:
        return _err(f"{e}\nVuelve a ejecutar `download-wikipedia update {folder}` para reanudar.")
    if not verified:
        print("Aviso: no se encontró suma SHA-256 publicada; no se pudo verificar la integridad.", file=sys.stderr)
    write_manifest(
        folder,
        Manifest(
            lang=lang, flavor=flavor, zim_file=path.name, source_url=release.url,
            release_date=release.date, size_bytes=path.stat().st_size, sha256_verified=verified,
        ),
    )
    print(f"Actualizada a {release.date}: {path}\nLa edición anterior se conserva en {folder}.")
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    try:
        print(fetch.get_page(args.url, Path(args.output_dir)))
    except Exception as e:  # noqa: BLE001 - mensaje claro al usuario
        return _err(str(e))
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    ok = True
    py = sys.version_info
    good = py >= (3, 11)
    ok &= good
    print(f"[{'OK' if good else 'FALLO'}] Python {py.major}.{py.minor}.{py.micro} (se necesita >= 3.11)")
    try:
        import importlib.metadata as md

        import libzim  # noqa: F401

        print(f"[OK] libzim {md.version('libzim')}")
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"[FALLO] libzim no se puede importar: {e}")
    free = shutil.disk_usage(Path.cwd()).free
    print(f"[OK] Espacio libre en el directorio actual: {_fmt_gb(free)}")
    return 0 if ok else 1


# -- parser -----------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="download-wikipedia", description="Descarga una Wikipedia (sin imágenes) y consúltala sin conexión.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--flavor", choices=zim.FLAVORS, default=zim.DEFAULT_FLAVOR, help="nopic = artículos completos sin imágenes (por defecto); mini = solo introducciones")
        sp.add_argument("--max-size-gb", type=float, default=DEFAULT_MAX_GB, help=f"límite de tamaño (por defecto {DEFAULT_MAX_GB})")
        sp.add_argument("--base-url", default=zim.BASE_URL, help=argparse.SUPPRESS)

    d = sub.add_parser("download", help="descargar la Wikipedia de un idioma")
    d.add_argument("--lang", required=True, help="código de idioma de Wikipedia: es, en, fr, simple...")
    d.add_argument("--dest", default=".", help="directorio donde se crea WIKIPEDIA_<IDIOMA> (por defecto, el actual)")
    d.add_argument("--mode", choices=("zim", "crawl"), default="zim")
    d.add_argument("--category", action="append", help="categoría de Wikipedia para limitar crawl (repetible)")
    d.add_argument("--depth", type=int,
                   help="niveles de subcategorías incluidos por crawl (0 = solo categorías indicadas)")
    d.add_argument("--yes", "-y", action="store_true", help="no pedir confirmación")
    d.add_argument("--dry-run", action="store_true", help="mostrar qué se haría sin descargar")
    common(d)
    d.set_defaults(func=cmd_download)

    s = sub.add_parser("serve", help="abrir la Wikipedia descargada en http://localhost")
    s.add_argument("path", help="carpeta WIKIPEDIA_XX o archivo .zim")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8080)
    s.add_argument("--open", action="store_true", help="abrir el visor en una pestaña del navegador")
    s.set_defaults(func=cmd_serve)

    i = sub.add_parser("info", help="ver edición y tamaño disponibles para un idioma")
    i.add_argument("--lang", required=True)
    common(i)
    i.set_defaults(func=cmd_info)

    u = sub.add_parser("update", help="comprobar y descargar una edición ZIM más reciente")
    u.add_argument("path", help="carpeta WIKIPEDIA_XX con manifest.json")
    u.add_argument("--max-size-gb", type=float, default=DEFAULT_MAX_GB)
    u.add_argument("--dry-run", action="store_true", help="comprobar sin descargar")
    u.add_argument("--yes", "-y", action="store_true", help="no pedir confirmación")
    u.add_argument("--base-url", default=zim.BASE_URL, help=argparse.SUPPRESS)
    u.set_defaults(func=cmd_update)

    g = sub.add_parser("get", help="descargar una sola página a un .html")
    g.add_argument("url")
    g.add_argument("-o", "--output-dir", default=".")
    g.set_defaults(func=cmd_get)

    sub.add_parser("doctor", help="comprobar que el entorno está bien").set_defaults(func=cmd_doctor)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
