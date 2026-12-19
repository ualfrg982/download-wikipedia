import pytest

from download_wikipedia.sources import zim

LISTING = """
<a href="wikipedia_es_all_maxi_2025-08.zim">x</a>
<a href="wikipedia_es_all_nopic_2025-06.zim">x</a>
<a href="wikipedia_es_all_nopic_2025-08.zim">x</a>
<a href="wikipedia_es_all_nopic_2025-08.zim.sha256">x</a>
<a href="wikipedia_en_all_nopic_2025-08.zim">x</a>
<a href="wikipedia_en-simple_all_nopic_2025-07.zim">x</a>
"""

CATALOG_LISTING = """
<html><body><table>
<tr><td><a href="wikipedia_es_all_nopic_2026-08.zim">wikipedia_es_all_nopic_2026-08.zim</a></td><td>2026-08-26 15:11</td><td>11G</td></tr>
<tr><td><a href="wikipedia_es_all_nopic_2026-10.zim">wikipedia_es_all_nopic_2026-10.zim</a></td><td>2026-10-13 23:56</td><td>12G</td></tr>
<tr><td><a href="wikipedia_es_all_mini_2026-10.zim">wikipedia_es_all_mini_2026-10.zim</a></td><td>2026-10-15 06:29</td><td>3.8G</td></tr>
<tr><td><a href="wikipedia_en-simple_all_mini_2026-09.zim">wikipedia_en-simple_all_mini_2026-09.zim</a></td><td>2026-09-28 05:18</td><td>506M</td></tr>
<tr><td><a href="wikipedia_be-tarask_all_nopic_2026-10.zim">wikipedia_be-tarask_all_nopic_2026-10.zim</a></td><td>2026-10-06 18:38</td><td>441M</td></tr>
<tr><td><a href="wikipedia_es_all_maxi_2026-10.zim">wikipedia_es_all_maxi_2026-10.zim</a></td><td>2026-10-13 23:56</td><td>99G</td></tr>
</table></body></html>
"""

APACHE_LISTING = """
<!DOCTYPE HTML><html><body><pre>
<a href="wikipedia_es_all_nopic_2026-08.zim">wikipedia_es_all_nopic_2026-08.zim</a>            2026-08-26 15:11   11G
<a href="wikipedia_es_all_nopic_2026-10.zim">wikipedia_es_all_nopic_2026-10.zim</a>            2026-10-13 23:56   12G
<a href="wikipedia_en-simple_all_mini_2026-09.zim">wikipedia_en-simple_all_mini_2026-09.zim</a>      2026-09-28 05:18  506M
<a href="wikipedia_es_basketball_nopic_2026-10.zim">wikipedia_es_basketball_nopic_2026-10.zim</a>    2026-10-13 23:56  100M
</pre></body></html>
"""


def test_picks_latest_nopic_es():
    rel = zim.latest(zim.parse_listing(LISTING, "es", "nopic"))
    assert rel.filename == "wikipedia_es_all_nopic_2025-08.zim"
    assert rel.url.endswith(rel.filename)


def test_does_not_mix_languages():
    assert [r.date for r in zim.parse_listing(LISTING, "en", "nopic")] == ["2025-08"]


def test_simple_alias():
    rel = zim.latest(zim.parse_listing(LISTING, "simple", "nopic"))
    assert rel.filename == "wikipedia_en-simple_all_nopic_2025-07.zim"


def test_maxi_is_rejected():
    with pytest.raises(ValueError):
        zim.parse_listing(LISTING, "es", "maxi")


def test_no_release():
    assert zim.latest(zim.parse_listing(LISTING, "fr", "nopic")) is None


def test_catalog_lists_latest_release_for_each_language_and_size_label():
    releases = zim.parse_catalog_listing(CATALOG_LISTING, "nopic")
    assert [(item.lang, item.date, item.size_label) for item in releases] == [
        ("be-tarask", "2026-10", "441M"),
        ("es", "2026-10", "12G"),
    ]


def test_catalog_supports_simple_and_variant_selection():
    mini = zim.parse_catalog_listing(CATALOG_LISTING, "mini")
    assert [(item.lang, item.date, item.size_label) for item in mini] == [
        ("es", "2026-10", "3.8G"),
        ("simple", "2026-09", "506M"),
    ]


def test_catalog_parses_real_apache_preformatted_index():
    nopic = zim.parse_catalog_listing(APACHE_LISTING, "nopic")
    mini = zim.parse_catalog_listing(APACHE_LISTING, "mini")

    assert [(item.lang, item.date, item.size_label) for item in nopic] == [
        ("es", "2026-10", "12G"),
    ]
    assert [(item.lang, item.date, item.size_label) for item in mini] == [
        ("simple", "2026-09", "506M"),
    ]


def test_hyphenated_wikipedia_language_code_is_preserved():
    assert [item.lang for item in zim.parse_listing(CATALOG_LISTING, "be-tarask", "nopic")] == [
        "be-tarask"
    ]


def test_catalog_fetches_the_directory_once(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(zim.fetch, "http_get", lambda url: (calls.append(url), CATALOG_LISTING.encode())[1])

    releases = zim.available_releases("nopic", cache_dir=tmp_path)

    assert len(calls) == 1
    assert len(releases) == 2
    assert releases[1].lang == "es"
