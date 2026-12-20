from datetime import datetime, timezone

from download_wikipedia.gui import (
    catalog_rows,
    catalog_action_priority,
    combine_catalogs,
    filter_downloads,
    format_download_date,
    format_size,
    format_transfer_size,
    format_progress_action,
    action_button_label,
    download_selection_key,
    parse_size,
    sort_value,
    _sort_tree,
)
from download_wikipedia.download_service import DownloadProgress
from download_wikipedia.gui_download_queue import DownloadEvent
from download_wikipedia.library import LocalDownload
from download_wikipedia.sources.catalog import CatalogSnapshot
from download_wikipedia.sources.zim import ZimRelease


def test_catalog_rows_localize_language_and_fallback_to_code():
    snapshot = CatalogSnapshot(
        "mini",
        (
            ZimRelease("a.zim", "https://example.test/a.zim", "2026-10", "mini", "es", "3.8G"),
            ZimRelease("b.zim", "https://example.test/b.zim", "2026-09", "mini", "simple", None),
        ),
        datetime(2026, 12, 19, tzinfo=timezone.utc),
    )

    assert catalog_rows(snapshot, {"es": "Spanish"}, "en") == [
        ("ES", "Spanish", "3.8 GB", "mini", "2026-10"),
        ("SIMPLE", "simple", "—", "mini", "2026-09"),
    ]
    assert catalog_rows(snapshot, {"es": "español"}, "es")[0][1] == "español"


def test_local_table_format_helpers():
    assert format_size(0) == "0 B"
    assert format_size(1536) == "1.5 KB"
    assert format_download_date("2026-12-19T10:00:00+00:00", "en") == "Dec 19, 2026"
    assert format_download_date("2026-12-19T10:00:00+00:00", "es") == "19/12/2026"


def test_size_sort_uses_numeric_units_and_download_format():
    assert parse_size("506.0 MB") < parse_size("1.4 GB / 3.8 GB") < parse_size("3.8 GB")
    assert sort_value("size", "900.0 MB") < sort_value("size", "1.1 GB")


def test_sort_tree_marks_only_active_column_and_resets_to_top():
    tree = _FakeTree({"size": ["2 GB", "100 MB"], "name": ["Zulu", "Alfa"]})
    state = {"column": None, "reverse": False}
    headings = {"size": "Size", "name": "Language"}

    _sort_tree(tree, "size", False, state=state, headings=headings)

    assert tree.rows == ["row1", "row0"]
    assert tree.heading("size", "text") == "↑ Size"
    assert tree.heading("name", "text") == "Language"
    assert tree.top == 0
    tree.heading("size", "command")()
    assert state == {"column": "size", "reverse": True}
    assert tree.heading("size", "text") == "↓ Size"
    assert tree.rows == ["row0", "row1"]


def test_sorting_action_prioritizes_queued_rows_in_fifo_order():
    tree = _FakeTree({"action": ["En cola - Cancelar", "En cola - Cancelar", "Descargar"]})
    state = {"column": None, "reverse": False}

    _sort_tree(
        tree, "action", False, state=state, headings={"action": "Estado / acción"},
        priorities={"row0": (0, 1), "row1": (0, 0)},
    )

    assert tree.rows == ["row1", "row0", "row2"]


def test_catalog_action_priority_places_completed_active_and_fifo_queue_in_order():
    downloaded = catalog_action_priority(None, "downloaded")
    active = catalog_action_priority("progress", None)
    first_queued = catalog_action_priority("queued", None, 0)
    next_queued = catalog_action_priority("queued", None, 1)
    available = catalog_action_priority(None, None)

    assert downloaded < active < first_queued < next_queued < available


def test_progress_actions_and_sizes_include_percentage_and_exact_total():
    progress = DownloadEvent(
        "es:nopic", "progress", DownloadProgress(27, 100, 1),
    )
    assert format_progress_action(progress, "Ver") == "27% - Ver"
    assert format_transfer_size(int(6.5 * 1024**3), int(12.4 * 1024**3)) == "6.5 GB / 12.4 GB"


def test_action_labels_are_visually_button_like():
    assert action_button_label("Descargar") == "[ Descargar ]"


def test_download_selection_key_survives_partial_status_change(tmp_path):
    partial = LocalDownload(
        "es", "nopic", tmp_path, None, 100, None, "2026-10", "", "partial",
    )
    complete = LocalDownload(
        "es", "nopic", tmp_path, tmp_path / "wikipedia_es_all_nopic_2026-10.zim",
        100, 100, "2026-10", "", "downloaded",
    )

    assert download_selection_key(partial) == download_selection_key(complete)


class _FakeTree:
    def __init__(self, columns):
        self.columns = tuple(columns)
        self.values = columns
        self.rows = [f"row{i}" for i in range(len(next(iter(columns.values()))))]
        self.headings = {column: {} for column in columns}
        self.top = None

    def __getitem__(self, key):
        assert key == "columns"
        return self.columns

    def get_children(self, _parent):
        return tuple(self.rows)

    def set(self, item, column):
        return self.values[column][int(item.removeprefix("row"))]

    def move(self, item, _parent, index):
        self.rows.remove(item)
        self.rows.insert(index, item)

    def heading(self, column, option=None, **kwargs):
        self.headings[column].update(kwargs)
        if option is not None:
            return self.headings[column].get(option)
        return self.headings[column]

    def yview_moveto(self, fraction):
        self.top = fraction


def test_download_filter_accepts_all_or_one_variant(tmp_path):
    entries = [
        LocalDownload("es", "nopic", tmp_path, None, 10, 10, "2026-10", "", "downloaded"),
        LocalDownload("es", "mini", tmp_path, None, 5, 5, "2026-10", "", "partial"),
    ]

    assert len(filter_downloads(entries, "all")) == 2
    assert [entry.flavor for entry in filter_downloads(entries, "mini")] == ["mini"]


def test_combine_catalogs_keeps_both_editions_for_each_language():
    fetched = datetime(2026, 12, 19, tzinfo=timezone.utc)
    nopic = CatalogSnapshot("nopic", (
        ZimRelease("n.zim", "https://example.test/n.zim", "2026-10", "nopic", "es", "12G"),
    ), fetched)
    mini = CatalogSnapshot("mini", (
        ZimRelease("m.zim", "https://example.test/m.zim", "2026-10", "mini", "es", "3.8G"),
    ), fetched)

    merged = combine_catalogs([nopic, mini])

    assert merged.flavor == "all"
    assert [(item.lang, item.flavor) for item in merged.releases] == [
        ("es", "mini"), ("es", "nopic"),
    ]
