from datetime import datetime, timezone

from download_wikipedia.gui import (
    catalog_rows,
    combine_catalogs,
    filter_downloads,
    format_download_date,
    format_size,
    parse_size,
    sort_value,
)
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
