"""Interfaz de escritorio Tkinter para catálogo, descargas y visor local."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import queue
import re
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import AppConfig, default_download_dir, load_config, save_config
from .library import LocalDownload, delete_download, discover_downloads
from .gui_download_queue import DownloadEvent, DownloadJob, SerialDownloadQueue
from .local_viewer import LocalViewerManager
from .server import _open_browser
from .sources.catalog import (
    CatalogSnapshot,
    get_catalog,
    get_language_names,
    language_name,
)
from .sources.zim import FLAVORS

REPOSITORY_URL = "https://github.com/ualfrg982/download-wikipedia"
LICENSE_URL = f"{REPOSITORY_URL}/blob/main/LICENSE"


def _set_window_icon(root: tk.Tk) -> None:
    """Aplica el PNG multiplataforma y el ICO nativo de Windows si están disponibles."""
    if getattr(sys, "frozen", False):
        asset_root = Path(sys._MEIPASS)
    else:
        asset_root = Path(__file__).resolve().parents[2]
    logo_dir = asset_root / "logo"
    png_path = logo_dir / "dw-logo.png"
    if png_path.is_file():
        try:
            root._download_wikipedia_icon = tk.PhotoImage(file=str(png_path))
            root.iconphoto(True, root._download_wikipedia_icon)
        except tk.TclError:
            pass


def _acquire_windows_instance() -> tuple[bool, tuple[Any, int] | None]:
    """Impide crear una segunda ventana en Windows desde cualquier punto de entrada."""
    if sys.platform != "win32":
        return True, None
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
    user32.FindWindowW.restype = ctypes.c_void_p
    user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    user32.MessageBoxW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
    user32.MessageBoxW.restype = ctypes.c_int
    mutex = kernel32.CreateMutexW(None, False, "Local\\ualfrg982.download-wikipedia")
    if not mutex:
        user32.MessageBoxW(None, "No se pudo iniciar la aplicación.", "Download Wikipedia", 0x10)
        return False, None
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        window = user32.FindWindowW(None, "download-wikipedia")
        if window:
            user32.ShowWindow(window, 9)  # SW_RESTORE
            user32.SetForegroundWindow(window)
        kernel32.CloseHandle(ctypes.c_void_p(mutex))
        return False, None
    return True, (kernel32, mutex)
    ico_path = logo_dir / "dw-logo.ico"
    if sys.platform == "win32" and ico_path.is_file():
        try:
            root.iconbitmap(str(ico_path))
            root.iconbitmap(default=str(ico_path))
        except tk.TclError:
            pass


def open_default_browser_tab(url: str) -> bool:
    """Abre un enlace en el navegador predeterminado, también desde WSL."""
    return _open_browser(url)

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "title": "download-wikipedia", "intro": "Intro", "wikipedias": "Wikipedias",
        "downloaded": "Downloaded", "language": "Interface language",
        "folder": "Download folder", "browse": "Browse…", "description_title": "About",
        "description": "Download a Wikipedia for offline reading. Choose a language and edition,\n"
                       "then open the downloaded encyclopedia in your browser.",
        "steps": "1. Choose the interface language and download folder.\n"
                 "2. Select a Wikipedia in the catalogue.\n"
                 "3. Open a completed download to read it offline.",
        "code": "Code", "name": "Language", "size": "Size", "edition": "Edition",
        "flavor": "Variant", "action": "Status / action", "refresh": "Refresh list",
        "download": "Download", "downloading": "Downloading…", "downloaded_status": "Downloaded",
        "progress": "Progress", "date": "Downloaded", "open": "Open",
        "refresh_downloads": "Refresh downloads",
        "folder_title": "Choose download folder",
        "intro_hint": "Your preferences are saved on this computer.",
        "variant": "Variant", "loading": "Loading catalogue…", "catalog_ready": "Catalogue ready.",
        "catalog_error": "Could not load catalogue: {error}",
        "catalog_warning": "Showing cached catalogue: {warning}", "empty_downloads": "No local downloads found.",
        "empty_variant": "No downloads match this variant.",
        "incomplete": "Incomplete", "sample_action": "This catalogue action is unavailable.",
        "github": "Project on GitHub: ", "license": "MIT License",
        "all": "All", "open_failed": "Could not open the local viewer: {error}",
        "viewer_opened": "Opening the local Wikipedia in your browser.",
        "delete_downloads": "Delete downloads",
        "delete_confirm": "Delete these selected items?\n\n{items}\nThe download location itself will be kept.",
        "delete_success": "Deleted {count} item(s).",
        "delete_error": "Deleted {count} item(s). Some items could not be deleted:\n{errors}",
        "queued": "Queued", "cancel": "Cancel", "download_error": "Download failed: {error}",
        "download_complete": "Download complete.",
        "queued_action": "Queued - Cancel", "starting_action": "Downloading… - View",
        "downloaded_action": "Downloaded - View", "error_action": "Error - Retry",
        "incomplete_action": "Incomplete - View", "view": "View",
    },
    "es": {
        "title": "download-wikipedia", "intro": "Intro", "wikipedias": "Wikipedias",
        "downloaded": "Descargadas", "language": "Idioma de la interfaz",
        "folder": "Carpeta de descargas", "browse": "Examinar…", "description_title": "Acerca del programa",
        "description": "Descarga una Wikipedia para leerla sin conexión. Elige un idioma y una edición,\n"
                       "y abre la enciclopedia descargada en el navegador.",
        "steps": "1. Elige el idioma de la interfaz y la carpeta de descarga.\n"
                 "2. Selecciona una Wikipedia del catálogo.\n"
                 "3. Abre una descarga terminada para leerla sin conexión.",
        "code": "Código", "name": "Idioma", "size": "Tamaño", "edition": "Edición",
        "flavor": "Variante", "action": "Estado / acción", "refresh": "Actualizar lista",
        "download": "Descargar", "downloading": "Descargando…", "downloaded_status": "Descargada",
        "progress": "Progreso", "date": "Descarga", "open": "Abrir",
        "refresh_downloads": "Actualizar descargas",
        "folder_title": "Elige la carpeta de descargas",
        "intro_hint": "Tus preferencias se guardan en este equipo.",
        "variant": "Variante", "loading": "Cargando catálogo…", "catalog_ready": "Catálogo actualizado.",
        "catalog_error": "No se pudo cargar el catálogo: {error}",
        "catalog_warning": "Se muestra el catálogo guardado en caché: {warning}", "empty_downloads": "No se encontraron descargas locales.",
        "empty_variant": "No hay descargas de esta variante.",
        "incomplete": "Incompleta", "sample_action": "Esta acción del catálogo no está disponible.",
        "github": "Proyecto en GitHub: ", "license": "Licencia MIT",
        "all": "Todas", "open_failed": "No se pudo abrir el visor local: {error}",
        "viewer_opened": "Abriendo la Wikipedia local en el navegador.",
        "delete_downloads": "Eliminar descargas",
        "delete_confirm": "¿Eliminar los elementos seleccionados?\n\n{items}\nLa ubicación de descargas se conservará.",
        "delete_success": "Se eliminaron {count} elemento(s).",
        "delete_error": "Se eliminaron {count} elemento(s). No se pudieron eliminar estos:\n{errors}",
        "queued": "En cola", "cancel": "Cancelar", "download_error": "Error de descarga: {error}",
        "download_complete": "Descarga completada.",
        "queued_action": "En cola - Cancelar", "starting_action": "Descargando… - Ver",
        "downloaded_action": "Descargada - Ver", "error_action": "Error - Reintentar",
        "incomplete_action": "Incompleta - Ver", "view": "Ver",
    },
}

def text_for(language: str) -> dict[str, str]:
    """Devuelve las etiquetas traducidas, con inglés como alternativa."""
    return TEXT.get(language, TEXT["en"])


def format_size(size: int) -> str:
    """Formatea bytes para las tablas locales."""
    amount = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.1f} {unit}" if unit != "B" else f"{int(amount)} B"
        amount /= 1024
    return f"{amount:.1f} TB"


def format_transfer_size(downloaded: int, total: int | None) -> str:
    """Formatea el avance y el tamaño total conocido de una transferencia."""
    total_label = format_size(total) if total is not None else "—"
    return f"{format_size(downloaded)} / {total_label}"


def format_progress_action(progress: DownloadEvent | None, action: str) -> str:
    """Combina el porcentaje disponible con una acción breve de fila."""
    fraction = progress.progress.fraction if progress and progress.progress else None
    if fraction is None:
        return action
    return f"{fraction:.0%} - {action}"


def action_button_label(action: str) -> str:
    """Distingue visualmente una acción de texto informativo en una celda."""
    return f"[ {action} ]" if action else ""


def download_selection_key(entry: LocalDownload) -> tuple[str, str, str, str]:
    """Identifica la misma edición aunque pase de parcial a completa."""
    return (entry.lang, entry.flavor, str(entry.folder), entry.release_date)


def catalog_action_priority(
    job_status: str | None,
    local_status: str | None,
    queue_index: int | None = None,
) -> tuple[int, int]:
    """Ordena estado/acción: completas, activa, cola FIFO y después disponibles."""
    if local_status in {"downloaded", "standalone"}:
        return (0, 0)
    if job_status in {"downloading", "progress"}:
        return (1, 0)
    if job_status == "queued":
        return (2, queue_index if queue_index is not None else 0)
    if job_status == "error":
        return (3, 0)
    if local_status == "partial":
        return (4, 0)
    return (5, 0)


def parse_size(value: str) -> float:
    """Convierte tamaños mostrados o etiquetas Kiwix en bytes para ordenar."""
    value = value.split("/", 1)[0].strip()
    match = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*([KMGTPE]?)(?:i?B)?\s*", value, re.IGNORECASE)
    if not match:
        return -1
    amount = float(match.group(1).replace(",", "."))
    unit = match.group(2).upper()
    power = {"": 0, "K": 1, "M": 2, "G": 3, "T": 4, "P": 5, "E": 6}[unit]
    return amount * 1024**power


def catalog_rows(snapshot: CatalogSnapshot, names: dict[str, str], locale: str) -> list[tuple[str, ...]]:
    """Convierte un snapshot de catálogo a filas localizadas para Treeview."""
    return [
        (release.lang.upper(), language_name(release.lang, locale, names),
         format_size(parse_size(release.size_label)) if release.size_label else "—",
         release.flavor, release.date)
        for release in snapshot.releases
    ]


def combine_catalogs(snapshots: list[CatalogSnapshot]) -> CatalogSnapshot:
    """Combina las cachés de variantes para la opción `all`."""
    warnings = [snapshot.warning for snapshot in snapshots if snapshot.warning]
    return CatalogSnapshot(
        flavor="all",
        releases=tuple(sorted(
            (release for snapshot in snapshots for release in snapshot.releases),
            key=lambda release: (release.lang, release.flavor),
        )),
        fetched_at=max(snapshot.fetched_at for snapshot in snapshots),
        stale=any(snapshot.stale for snapshot in snapshots),
        warning="; ".join(warnings),
    )


def format_download_date(value: str, locale: str) -> str:
    """Presenta `downloaded_at` en el formato de fecha de la interfaz."""
    if not value:
        return ""
    try:
        date = datetime.fromisoformat(value)
    except ValueError:
        return value
    return date.strftime("%b %d, %Y" if locale == "en" else "%d/%m/%Y")


def sort_value(column: str, value: str, locale: str = "en") -> tuple[int, str | float]:
    """Devuelve una clave numérica para tamaños y cronológica para fechas."""
    if column == "size":
        return (0, parse_size(value))
    if column == "date":
        if not value:
            return (0, -1.0)
        date_format = "%b %d, %Y" if locale == "en" else "%d/%m/%Y"
        try:
            return (0, datetime.strptime(value, date_format).timestamp())
        except ValueError:
            return (1, value.casefold())
    return (1, value.casefold())


def _bind_tree_sort(
    tree: ttk.Treeview,
    state: dict[str, Any],
    headings: dict[str, str],
    locale: str,
    priorities: dict[str, tuple[Any, ...]] | None = None,
) -> None:
    """Dibuja los indicadores de orden y conecta los encabezados."""
    for column, label in headings.items():
        arrow = ""
        if state["column"] == column:
            arrow = "↓ " if state["reverse"] else "↑ "
        tree.heading(
            column,
            text=arrow + label,
            command=lambda selected=column: _sort_tree(
                tree,
                selected,
                not state["reverse"] if state["column"] == selected else False,
                locale,
                state=state,
                headings=headings,
                priorities=priorities,
            ),
        )


def _sort_tree(
    tree: ttk.Treeview,
    column: str,
    reverse: bool,
    locale: str = "en",
    *,
    state: dict[str, Any],
    headings: dict[str, str],
    priorities: dict[str, tuple[Any, ...]] | None = None,
) -> None:
    state["column"] = column
    state["reverse"] = reverse
    rows = [
        ((0, priorities[item]) if column == "action" and priorities and item in priorities
         else (1, sort_value(column, tree.set(item, column), locale)), item)
        for item in tree.get_children("")
    ]
    for index, (_, item) in enumerate(sorted(rows, reverse=reverse)):
        tree.move(item, "", index)
    _bind_tree_sort(tree, state, headings, locale, priorities)
    tree.yview_moveto(0)


def _restore_tree_sort(
    tree: ttk.Treeview,
    state: dict[str, Any],
    headings: dict[str, str],
    locale: str,
    priorities: dict[str, tuple[Any, ...]] | None = None,
) -> None:
    if state["column"] in headings:
        _sort_tree(
            tree, state["column"], state["reverse"], locale,
            state=state, headings=headings, priorities=priorities,
        )
    else:
        _bind_tree_sort(tree, state, headings, locale, priorities)
        tree.yview_moveto(0)


def filter_downloads(entries: list[LocalDownload], flavor: str) -> list[LocalDownload]:
    """Filtra la biblioteca por variante, conservando todas si se elige `all`."""
    return entries if flavor == "all" else [entry for entry in entries if entry.flavor == flavor]


def _download_iid(entry: LocalDownload) -> str:
    """Genera un identificador de fila único incluso para ediciones duplicadas en disco."""
    source = entry.partial_path or entry.zim_path or entry.folder
    return f"{entry.lang}:{entry.flavor}:{entry.status}:{entry.release_date}:{source}"


class DesktopApp:
    """Ventana de 0.2 con preferencias, catálogo y biblioteca local."""

    def __init__(self, root: tk.Tk, settings_path: Path | str | None = None):
        self.root = root
        _set_window_icon(root)
        self.settings_path = settings_path
        self.config = load_config(settings_path)
        self.language_var = tk.StringVar(master=root, value=self.config.ui_language)
        self.folder_var = tk.StringVar(value=self.config.download_dir)
        self.catalog_flavor = "all"
        self.flavor_var = tk.StringVar(master=root, value=text_for(self.config.ui_language)["all"])
        self.download_variant = "all"
        self.catalog_events: queue.Queue[tuple[int, CatalogSnapshot | None, dict[str, str], str]] = queue.Queue()
        self.viewer_events: queue.Queue[tuple[bool, str]] = queue.Queue()
        self.viewer_manager = LocalViewerManager()
        self.download_events: queue.Queue[DownloadEvent] = queue.Queue()
        self.download_status: dict[str, str] = {}
        self.download_progress: dict[str, DownloadEvent] = {}
        self.queued_job_order: list[str] = []
        self.catalog_sort_priorities: dict[str, tuple[Any, ...]] = {}
        self.download_queue = SerialDownloadQueue(on_event=self.download_events.put)
        self._closing = False
        self.viewer_events: queue.Queue[tuple[bool, str]] = queue.Queue()
        self.viewer_manager = LocalViewerManager()
        self.catalog_generation = 0
        self.catalog_snapshot: CatalogSnapshot | None = None
        self.language_names: dict[str, str] = {}
        self.local_downloads: list[LocalDownload] = []
        self.downloaded_entries_by_iid: dict[str, LocalDownload] = {}
        self.sort_states = {
            "catalog": {"column": None, "reverse": False},
            "downloads": {"column": None, "reverse": False},
        }
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._refresh_downloaded()
        self._start_catalog_load()
        self.root.after(100, self._poll_catalog)

    @property
    def labels(self) -> dict[str, str]:
        return text_for(self.config.ui_language)

    def _build(self) -> None:
        labels = self.labels
        self.root.title(labels["title"])
        self.root.minsize(760, 480)
        for child in self.root.winfo_children():
            child.destroy()
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)
        self.intro_tab = ttk.Frame(self.notebook, padding=18)
        self.wikipedias_tab = ttk.Frame(self.notebook, padding=12)
        self.downloaded_tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(self.intro_tab, text=labels["intro"])
        self.notebook.add(self.wikipedias_tab, text=labels["wikipedias"])
        self.notebook.add(self.downloaded_tab, text=labels["downloaded"])
        self._build_intro()
        self._build_wikipedias()
        self._build_downloaded()

    def _build_intro(self) -> None:
        labels = self.labels
        tab = self.intro_tab
        tab.columnconfigure(1, weight=1)
        ttk.Label(tab, text=labels["language"]).grid(row=0, column=0, sticky="w", pady=8)
        language = ttk.Combobox(
            tab, state="readonly", width=18, values=("English", "Español"),
        )
        language.current(0 if self.config.ui_language == "en" else 1)
        language.grid(row=0, column=1, sticky="w", padx=(14, 0), pady=8)
        language.bind("<<ComboboxSelected>>", self._language_changed)
        ttk.Label(tab, text=labels["folder"]).grid(row=1, column=0, sticky="w", pady=8)
        folder_entry = ttk.Entry(tab, textvariable=self.folder_var)
        folder_entry.grid(
            row=1, column=1, sticky="ew", padx=(14, 8), pady=8,
        )
        folder_entry.bind("<FocusOut>", lambda _event: self._folder_changed())
        folder_entry.bind("<Return>", lambda _event: self._folder_changed())
        ttk.Button(tab, text=labels["browse"], command=self._browse).grid(row=1, column=2, pady=8)
        ttk.Separator(tab).grid(row=2, column=0, columnspan=3, sticky="ew", pady=18)
        ttk.Label(tab, text=labels["description_title"], font=("TkDefaultFont", 12, "bold")).grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(0, 8),
        )
        ttk.Label(tab, text=labels["description"], justify="left", wraplength=680).grid(
            row=4, column=0, columnspan=3, sticky="w", pady=(0, 12),
        )
        ttk.Label(tab, text=labels["steps"], justify="left", wraplength=680).grid(
            row=5, column=0, columnspan=3, sticky="w", pady=(0, 12),
        )
        ttk.Label(tab, text=labels["intro_hint"], foreground="#555555").grid(
            row=6, column=0, columnspan=3, sticky="w",
        )
        link_font = ("TkDefaultFont", 9, "underline")
        link_style = ttk.Style(self.root)
        link_style.configure(
            "ProjectLink.TButton", foreground="#0645ad", padding=0,
            relief="flat", font=link_font,
        )
        self._add_link(
            tab, labels["github"] + REPOSITORY_URL, REPOSITORY_URL, 7,
        )
        self._add_link(tab, labels["license"], LICENSE_URL, 8)

    @staticmethod
    def _add_link(tab: ttk.Frame, text: str, url: str, row: int) -> None:
        link = ttk.Button(
            tab, text=text, style="ProjectLink.TButton", cursor="hand2", takefocus=True,
            command=lambda: open_default_browser_tab(url),
        )
        link.grid(row=row, column=0, columnspan=3, sticky="w", pady=(14 if row == 7 else 0, 0))

    def _build_wikipedias(self) -> None:
        labels = self.labels
        tab = self.wikipedias_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)
        toolbar = ttk.Frame(tab)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        toolbar.columnconfigure(3, weight=1)
        ttk.Label(toolbar, text=labels["variant"]).grid(row=0, column=0, sticky="w")
        flavor_values = (labels["all"], *FLAVORS)
        flavor = ttk.Combobox(toolbar, state="readonly", width=9, values=flavor_values, textvariable=self.flavor_var)
        shown_flavor = labels["all"] if self.catalog_flavor == "all" else self.catalog_flavor
        self.flavor_var.set(shown_flavor)
        flavor.grid(row=0, column=1, padx=(8, 14), sticky="w")
        flavor.bind("<<ComboboxSelected>>", self._catalog_variant_changed)
        self.catalog_status = ttk.Label(toolbar, text=labels["loading"], wraplength=650)
        self.catalog_status.grid(row=0, column=3, sticky="w")
        ttk.Button(toolbar, text=labels["refresh"], command=self._refresh).grid(
            row=0, column=4, sticky="e", padx=(10, 0),
        )
        columns = ("code", "name", "size", "flavor", "edition", "action")
        self.wiki_tree = ttk.Treeview(tab, columns=columns, show="headings", height=12)
        widths = {"code": 75, "name": 190, "size": 115, "edition": 100, "flavor": 90, "action": 165}
        self.catalog_headings = {column: labels[key] for column, key in zip(
            columns, ("code", "name", "size", "flavor", "edition", "action"),
        )}
        for column, key in zip(columns, ("code", "name", "size", "flavor", "edition", "action")):
            self.wiki_tree.column(column, width=widths[column], anchor="w")
        _bind_tree_sort(
            self.wiki_tree, self.sort_states["catalog"], self.catalog_headings,
            self.config.ui_language, self.catalog_sort_priorities,
        )
        self.wiki_tree.grid(row=1, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(tab, orient="vertical", command=self.wiki_tree.yview)
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.wiki_tree.configure(yscrollcommand=scrollbar.set)
        self.wiki_tree.bind("<ButtonRelease-1>", self._wiki_action)
        self.wiki_tree.bind("<Motion>", self._action_pointer_motion)
        self.wiki_tree.bind("<Leave>", lambda _event: self.wiki_tree.configure(cursor=""))
        if self.catalog_snapshot is None:
            self._clear_wikipedias()
        else:
            self._render_catalog()

    def _clear_wikipedias(self) -> None:
        for item in self.wiki_tree.get_children(""):
            self.wiki_tree.delete(item)
        self.catalog_sort_priorities.clear()
        _restore_tree_sort(
            self.wiki_tree, self.sort_states["catalog"], self.catalog_headings,
            self.config.ui_language, self.catalog_sort_priorities,
        )

    def _build_downloaded(self) -> None:
        labels = self.labels
        tab = self.downloaded_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)
        filter_bar = ttk.Frame(tab)
        filter_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(filter_bar, text=labels["variant"]).pack(side="left")
        variant_filter = ttk.Combobox(
            filter_bar, state="readonly", width=10,
            values=(labels["all"], *FLAVORS),
        )
        variant_filter.set(labels["all"] if self.download_variant == "all" else self.download_variant)
        self.download_variant_combo = variant_filter
        variant_filter.pack(side="left", padx=(8, 0))
        variant_filter.bind("<<ComboboxSelected>>", self._download_filter_changed)
        columns = ("code", "name", "size", "flavor", "date", "action")
        self.downloaded_tree = ttk.Treeview(
            tab, columns=columns, show="headings", height=12, selectmode="extended",
        )
        keys = ("code", "name", "size", "flavor", "date", "action")
        widths = (85, 200, 155, 90, 140, 160)
        self.download_headings = {column: labels[key] for column, key in zip(columns, keys)}
        for column, key, width in zip(columns, keys, widths):
            self.downloaded_tree.column(column, width=width, anchor="w")
        _bind_tree_sort(self.downloaded_tree, self.sort_states["downloads"], self.download_headings, self.config.ui_language)
        self.downloaded_tree.grid(row=1, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(tab, orient="vertical", command=self.downloaded_tree.yview)
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.downloaded_tree.configure(yscrollcommand=scrollbar.set)
        self.downloaded_tree.bind("<ButtonRelease-1>", self._download_action)
        self.downloaded_tree.bind("<<TreeviewSelect>>", self._download_selection_changed)
        self.downloaded_tree.bind("<Motion>", self._action_pointer_motion)
        self.downloaded_tree.bind("<Leave>", lambda _event: self.downloaded_tree.configure(cursor=""))
        self.delete_button = ttk.Button(
            filter_bar, text=labels["delete_downloads"], state="disabled",
            command=self._delete_selected_downloads,
        )
        self.delete_button.pack(
            side="right", padx=(8, 0),
        )
        ttk.Button(filter_bar, text=labels["refresh_downloads"], command=self._refresh_downloaded).pack(
            side="right",
        )
        self._render_downloads()

    def _save(self) -> None:
        self.config = AppConfig(self.config.ui_language, self.folder_var.get())
        try:
            save_config(self.config, self.settings_path)
        except OSError as error:
            messagebox.showerror(self.labels["title"], str(error), parent=self.root)

    def _language_changed(self, event: Any) -> None:
        combo = event.widget
        self.config = AppConfig("es" if combo.get() == "Español" else "en", self.folder_var.get())
        self.language_var.set(self.config.ui_language)
        self._save()
        self._build()
        self._refresh_downloaded()
        self._start_catalog_load()

    def _browse(self) -> None:
        selected = filedialog.askdirectory(
            title=self.labels["folder_title"], initialdir=self.folder_var.get() or str(default_download_dir()),
        )
        if selected:
            self.folder_var.set(selected)
            self._save()
            self._refresh_downloaded()

    def _refresh(self) -> None:
        self._start_catalog_load(refresh=True)

    def _folder_changed(self) -> None:
        self._save()
        self._refresh_downloaded()

    def _refresh_downloaded(self) -> None:
        self.local_downloads = discover_downloads(self.folder_var.get())
        self._render_downloads()

    def _render_downloads(self) -> None:
        if not hasattr(self, "downloaded_tree"):
            return
        labels = self.labels
        selected_keys = {
            download_selection_key(self.downloaded_entries_by_iid[item])
            for item in self.downloaded_tree.selection()
            if item in self.downloaded_entries_by_iid
        }
        focused = self.downloaded_entries_by_iid.get(self.downloaded_tree.focus())
        focused_key = download_selection_key(focused) if focused else None
        for item in self.downloaded_tree.get_children(""):
            self.downloaded_tree.delete(item)
        self.downloaded_entries_by_iid.clear()
        entries = filter_downloads(self.local_downloads, self.download_variant)
        if not entries:
            message = labels["empty_downloads"] if not self.local_downloads else labels["empty_variant"]
            self.downloaded_tree.insert("", "end", values=("", message, "", "", "", ""))
            if hasattr(self, "delete_button"):
                self.delete_button.configure(state="disabled")
            _restore_tree_sort(
                self.downloaded_tree, self.sort_states["downloads"], self.download_headings,
                self.config.ui_language,
            )
            self._download_selection_changed()
            return
        for entry in entries:
            name = self.language_names.get(entry.lang, entry.lang)
            if entry.status == "partial":
                job_id = f"{entry.lang}:{entry.flavor}"
                event = self.download_progress.get(job_id)
                progress = event.progress if event else None
                if self.download_status.get(job_id) in {"downloading", "progress"}:
                    done = progress.downloaded_bytes if progress else entry.size_bytes
                    total = progress.total_bytes if progress else None
                    size = format_transfer_size(done, total)
                    action = format_progress_action(
                        event, f"{labels['cancel']}" if progress else labels["starting_action"].split(" - ", 1)[-1],
                    )
                else:
                    size = format_transfer_size(entry.size_bytes, entry.total_bytes)
                    action = labels["incomplete"]
                date = ""
                is_action = self.download_status.get(job_id) in {"downloading", "progress"}
            else:
                size = format_size(entry.size_bytes)
                action = labels["open"]
                date = format_download_date(entry.downloaded_at, self.config.ui_language)
                is_action = True
            iid = _download_iid(entry)
            self.downloaded_entries_by_iid[iid] = entry
            self.downloaded_tree.insert(
                "", "end", iid=iid,
                values=(
                    entry.lang.upper(), name, size, entry.flavor, date,
                    action_button_label(action) if is_action else action,
                ),
            )
        _restore_tree_sort(
            self.downloaded_tree, self.sort_states["downloads"], self.download_headings,
            self.config.ui_language,
        )
        selected_iids = [
            iid for iid, entry in self.downloaded_entries_by_iid.items()
            if download_selection_key(entry) in selected_keys
        ]
        if selected_iids:
            self.downloaded_tree.selection_set(*selected_iids)
        if focused_key is not None:
            focused_iid = next((
                iid for iid, entry in self.downloaded_entries_by_iid.items()
                if download_selection_key(entry) == focused_key
            ), None)
            if focused_iid is not None:
                self.downloaded_tree.focus(focused_iid)
        self._download_selection_changed()

    def _download_selection_changed(self, _event: Any = None) -> None:
        if not hasattr(self, "delete_button"):
            return
        selected = [
            self.downloaded_entries_by_iid[item]
            for item in self.downloaded_tree.selection()
            if item in self.downloaded_entries_by_iid
        ]
        deletable = bool(selected) and all(
            not (
                entry.status == "partial"
                and self.download_status.get(f"{entry.lang}:{entry.flavor}")
                in {"downloading", "progress"}
            )
            for entry in selected
        )
        self.delete_button.configure(state="normal" if deletable else "disabled")

    def _delete_selected_downloads(self) -> None:
        selected = [
            self.downloaded_entries_by_iid[item]
            for item in self.downloaded_tree.selection()
            if item in self.downloaded_entries_by_iid
        ]
        if not selected or any(
            entry.status == "partial"
            and self.download_status.get(f"{entry.lang}:{entry.flavor}") in {"downloading", "progress"}
            for entry in selected
        ):
            return
        items = "\n".join(
            f"• {entry.lang.upper()} / {entry.flavor}\n  "
            f"{entry.partial_path or entry.zim_path or entry.folder}"
            for entry in selected
        )
        if not messagebox.askyesno(
            self.labels["delete_downloads"],
            self.labels["delete_confirm"].format(items=items),
            parent=self.root,
        ):
            return
        deleted = 0
        errors: list[str] = []
        for entry in selected:
            try:
                if entry.zim_path is not None:
                    self.viewer_manager.close_path(entry.zim_path)
                delete_download(entry, self.folder_var.get())
            except (OSError, ValueError) as error:
                errors.append(f"{entry.lang.upper()} / {entry.flavor}: {error}")
            else:
                deleted += 1
        self._refresh_downloaded()
        if errors:
            messagebox.showerror(
                self.labels["delete_downloads"],
                self.labels["delete_error"].format(count=deleted, errors="\n".join(errors)),
                parent=self.root,
            )
        elif deleted:
            messagebox.showinfo(
                self.labels["delete_downloads"],
                self.labels["delete_success"].format(count=deleted),
                parent=self.root,
            )

    def _start_catalog_load(self, refresh: bool = False) -> None:
        self.catalog_generation += 1
        generation = self.catalog_generation
        flavor = self.catalog_flavor
        locale = self.config.ui_language
        if hasattr(self, "catalog_status"):
            self.catalog_status.configure(text=self.labels["loading"])
        if self.catalog_snapshot is not None and self.catalog_snapshot.flavor != flavor:
            self.catalog_snapshot = None
            if hasattr(self, "wiki_tree"):
                self._clear_wikipedias()

        def load() -> None:
            try:
                if flavor == "all":
                    snapshots = [get_catalog(item, refresh=refresh) for item in FLAVORS]
                    snapshot = combine_catalogs(snapshots)
                else:
                    snapshot = get_catalog(flavor, refresh=refresh)
                try:
                    names_snapshot = get_language_names(locale, refresh=refresh)
                    names = names_snapshot.names
                    warning = snapshot.warning or names_snapshot.warning
                except Exception as error:  # noqa: BLE001 - los códigos son un fallback aceptable
                    names = {}
                    warning = f"{snapshot.warning} {error}".strip()
                self.catalog_events.put((generation, snapshot, names, warning))
            except Exception as error:  # noqa: BLE001 - se presenta en la interfaz
                self.catalog_events.put((generation, None, {}, str(error)))

        threading.Thread(target=load, name="wikipedia-catalog", daemon=True).start()

    def _poll_catalog(self) -> None:
        try:
            while True:
                generation, snapshot, names, warning = self.catalog_events.get_nowait()
                if generation != self.catalog_generation:
                    continue
                if snapshot is None:
                    self.catalog_status.configure(
                        text=self.labels["catalog_error"].format(error=warning),
                    )
                    continue
                self.catalog_snapshot = snapshot
                self.language_names = names
                self._render_catalog()
                self._render_downloads()
                status = (
                    self.labels["catalog_warning"].format(warning=warning)
                    if warning else self.labels["catalog_ready"]
                )
                self.catalog_status.configure(text=status)
        except queue.Empty:
            pass
        try:
            while True:
                succeeded, detail = self.viewer_events.get_nowait()
                if not succeeded:
                    messagebox.showerror(
                        self.labels["title"],
                        self.labels["open_failed"].format(error=detail),
                        parent=self.root,
                    )
        except queue.Empty:
            pass
        try:
            while True:
                event = self.download_events.get_nowait()
                self.download_status[event.job_id] = event.status
                if event.status == "queued":
                    if event.job_id not in self.queued_job_order:
                        self.queued_job_order.append(event.job_id)
                else:
                    try:
                        self.queued_job_order.remove(event.job_id)
                    except ValueError:
                        pass
                if event.status == "progress":
                    self.download_progress[event.job_id] = event
                if event.status == "error":
                    messagebox.showerror(
                        self.labels["title"],
                        self.labels["download_error"].format(error=event.detail),
                        parent=self.root,
                    )
                if event.status in {"downloaded", "cancelled", "error"}:
                    self._refresh_downloaded()
                elif event.status == "progress":
                    lang, flavor = event.job_id.split(":", 1)
                    has_partial = any(
                        item.lang == lang and item.flavor == flavor and item.status == "partial"
                        for item in self.local_downloads
                    )
                    if not has_partial:
                        self._refresh_downloaded()
                    else:
                        self._render_downloads()
                self._render_catalog()
        except queue.Empty:
            pass
        self.root.after(100, self._poll_catalog)

    def _render_catalog(self) -> None:
        if self.catalog_snapshot is None or not hasattr(self, "wiki_tree"):
            return
        labels = self.labels
        rows = catalog_rows(self.catalog_snapshot, self.language_names, self.config.ui_language)
        self.catalog_sort_priorities.clear()
        for item in self.wiki_tree.get_children(""):
            self.wiki_tree.delete(item)
        local = {(entry.lang, entry.flavor): entry.status for entry in self.local_downloads}
        for release, row in zip(self.catalog_snapshot.releases, rows):
            local_status = local.get((release.lang, release.flavor))
            job_id = f"{release.lang}:{release.flavor}"
            job_status = self.download_status.get(job_id)
            if job_status == "queued":
                status = labels["queued_action"]
            elif job_status == "downloading":
                status = labels["starting_action"]
            elif job_status == "progress":
                status = format_progress_action(
                    self.download_progress.get(job_id), labels["view"],
                )
            elif local_status in {"downloaded", "standalone"}:
                status = labels["downloaded_action"]
            elif local_status == "partial":
                status = labels["incomplete_action"]
            elif job_status == "error":
                status = labels["error_action"]
            else:
                status = labels["download"]
            iid = f"{release.lang}:{release.flavor}"
            queue_index = (
                self.queued_job_order.index(job_id) if job_id in self.queued_job_order else None
            )
            self.catalog_sort_priorities[iid] = catalog_action_priority(
                job_status, local_status, queue_index,
            )
            self.wiki_tree.insert(
                "", "end", iid=iid,
                values=(row[0], row[1], row[2], row[3], row[4], action_button_label(status)),
            )
        _restore_tree_sort(
            self.wiki_tree, self.sort_states["catalog"], self.catalog_headings,
            self.config.ui_language, self.catalog_sort_priorities,
        )

    def _catalog_variant_changed(self, event: Any) -> None:
        self.catalog_flavor = "all" if event.widget.get() == self.labels["all"] else event.widget.get()
        self._start_catalog_load()

    def _download_filter_changed(self, event: Any) -> None:
        self.download_variant = "all" if event.widget.get() == self.labels["all"] else event.widget.get()
        self._render_downloads()

    def _wiki_action(self, event: Any) -> None:
        tree = event.widget
        row = tree.identify_row(event.y)
        if not row or tree.identify_column(event.x) != f"#{len(tree['columns'])}":
            return
        if ":" not in row:
            messagebox.showinfo(self.labels["title"], self.labels["sample_action"], parent=self.root)
            return
        lang, flavor = row.split(":", 1)
        entry = next((
            local for local in self.local_downloads
            if local.lang == lang and local.flavor == flavor
            and local.status in {"downloaded", "standalone", "partial"}
        ), None)
        job_id = f"{lang}:{flavor}"
        job_status = self.download_status.get(job_id)
        if job_status == "queued":
            self.download_queue.cancel(job_id)
            return
        if job_status in {"downloading", "progress"}:
            self._show_download_entry(entry, job_id)
            return
        if entry and entry.status in {"downloaded", "standalone"}:
            self._show_download_entry(entry, job_id)
            return
        if entry and entry.status == "partial":
            self._show_download_entry(entry, job_id)
            return
        release = next((
            item for item in self.catalog_snapshot.releases
            if item.lang == lang and item.flavor == flavor
        ), None) if self.catalog_snapshot else None
        if release is None:
            messagebox.showinfo(self.labels["title"], self.labels["sample_action"], parent=self.root)
            return
        try:
            self.download_queue.enqueue(DownloadJob(
                job_id, release, Path(self.folder_var.get()).expanduser(), None, 100,
            ))
        except Exception as error:  # noqa: BLE001 - estado de interfaz cerrada
            messagebox.showerror(self.labels["title"], str(error), parent=self.root)

    def _show_download_entry(self, entry: LocalDownload | None, job_id: str) -> None:
        self._refresh_downloaded()
        if self.download_variant != "all":
            self.download_variant = "all"
            self.download_variant_combo.set(self.labels["all"])
            self._render_downloads()
        self.notebook.select(self.downloaded_tab)
        if entry is None:
            lang, flavor = job_id.split(":", 1)
            entry = next((
                item for item in self.local_downloads
                if item.lang == lang and item.flavor == flavor and item.status == "partial"
            ), None)
        if entry is not None:
            iid = _download_iid(entry)
            if iid in self.downloaded_tree.get_children(""):
                self.downloaded_tree.selection_set(iid)
                self.downloaded_tree.see(iid)

    def _open_viewer(self, entry: LocalDownload) -> None:
        if entry.zim_path is None:
            return

        def open_viewer() -> None:
            try:
                self.viewer_manager.open(entry.zim_path)
            except Exception as error:  # noqa: BLE001 - se informa en el hilo de Tk
                self.viewer_events.put((False, str(error)))
            else:
                self.viewer_events.put((True, ""))

        threading.Thread(target=open_viewer, name=f"open-wikipedia-{entry.lang}", daemon=True).start()

    def _download_action(self, event: Any) -> None:
        tree = event.widget
        row = tree.identify_row(event.y)
        if not row or tree.identify_column(event.x) != f"#{len(tree['columns'])}":
            return
        entry = self.downloaded_entries_by_iid.get(row)
        if entry is None:
            return
        if entry.status == "partial":
            job_id = f"{entry.lang}:{entry.flavor}"
            if self.download_status.get(job_id) in {"downloading", "progress"}:
                self.download_queue.cancel(job_id)
            return
        if entry.status in {"downloaded", "standalone"}:
            self._open_viewer(entry)

    def _action_pointer_motion(self, event: Any) -> None:
        tree = event.widget
        row = tree.identify_row(event.y)
        action_column = f"#{len(tree['columns'])}"
        value = tree.set(row, "action") if row else ""
        actionable = row and value.startswith("[ ") and value.endswith(" ]")
        tree.configure(
            cursor="hand2" if actionable and tree.identify_column(event.x) == action_column else "",
        )

    def _on_close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self.download_queue.close()
        self._wait_for_download_shutdown()

    def _wait_for_download_shutdown(self) -> None:
        if not self.download_queue.wait_idle(timeout=0):
            self.root.after(100, self._wait_for_download_shutdown)
            return
        self.viewer_manager.close()
        self.root.quit()
        self.root.destroy()


def main() -> None:
    allowed, windows_instance = _acquire_windows_instance()
    if not allowed:
        return
    try:
        root = tk.Tk()
        DesktopApp(root)
        root.mainloop()
    finally:
        if windows_instance is not None:
            kernel32, mutex = windows_instance
            kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
