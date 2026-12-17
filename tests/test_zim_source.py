import pytest

from download_wikipedia.sources import zim

LISTING = """
<a href="wikipedia_es_all_maxi_2025-08.zim">x</a>
<a href="wikipedia_es_all_nopic_2025-06.zim">x</a>
<a href="wikipedia_es_all_nopic_2025-08.zim">x</a>
<a href="wikipedia_es_all_nopic_2025-08.zim.sha256">x</a>
<a href="wikipedia_en_all_nopic_2025-08.zim">x</a>
<a href="wikipedia_en_simple_all_nopic_2025-07.zim">x</a>
"""


def test_picks_latest_nopic_es():
    rel = zim.latest(zim.parse_listing(LISTING, "es", "nopic"))
    assert rel.filename == "wikipedia_es_all_nopic_2025-08.zim"
    assert rel.url.endswith(rel.filename)


def test_does_not_mix_languages():
    assert [r.date for r in zim.parse_listing(LISTING, "en", "nopic")] == ["2025-08"]


def test_simple_alias():
    rel = zim.latest(zim.parse_listing(LISTING, "simple", "nopic"))
    assert rel.filename == "wikipedia_en_simple_all_nopic_2025-07.zim"


def test_maxi_is_rejected():
    with pytest.raises(ValueError):
        zim.parse_listing(LISTING, "es", "maxi")


def test_no_release():
    assert zim.latest(zim.parse_listing(LISTING, "fr", "nopic")) is None
