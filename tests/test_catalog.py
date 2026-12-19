from __future__ import annotations

import json
import urllib.parse

import pytest

from download_wikipedia.sources import catalog, zim


LISTING = """
<table>
<tr><td><a href="wikipedia_es_all_nopic_2026-10.zim">file</a></td><td>2026-10-13 23:56</td><td>12G</td></tr>
<tr><td><a href="wikipedia_en-simple_all_nopic_2026-10.zim">file</a></td><td>2026-10-13 23:56</td><td>1G</td></tr>
</table>
"""


LANGUAGE_RESPONSE = {
    "query": {
        "languages": [
            {"code": "en", "name": "inglés"},
            {"code": "es", "name": "español"},
            {"code": "en-simple", "name": "inglés sencillo"},
        ]
    }
}


def test_catalog_is_fetched_once_and_cached(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(catalog.fetch, "http_get", lambda url: (calls.append(url), LISTING.encode())[1])

    first = catalog.get_catalog("nopic", cache_dir=tmp_path)
    second = catalog.get_catalog("nopic", cache_dir=tmp_path)

    assert len(calls) == 1
    assert first.releases == second.releases
    assert first.stale is False and second.stale is False
    assert [release.lang for release in first.releases] == ["es", "simple"]
    assert (tmp_path / "catalog-nopic.json").is_file()


def test_refresh_updates_the_catalog_cache(monkeypatch, tmp_path):
    responses = [LISTING.encode(), LISTING.replace("2026-10", "2026-11").encode()]
    monkeypatch.setattr(catalog.fetch, "http_get", lambda url: responses.pop(0))

    original = catalog.get_catalog("nopic", cache_dir=tmp_path)
    refreshed = catalog.get_catalog("nopic", cache_dir=tmp_path, refresh=True)

    assert original.releases[0].date == "2026-10"
    assert refreshed.releases[0].date == "2026-11"
    assert refreshed.fetched_at > original.fetched_at


def test_catalog_uses_stale_cache_when_network_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(catalog.fetch, "http_get", lambda url: LISTING.encode())
    saved = catalog.get_catalog("nopic", cache_dir=tmp_path)
    monkeypatch.setattr(catalog.fetch, "http_get", lambda url: (_ for _ in ()).throw(RuntimeError("offline")))

    stale = catalog.get_catalog("nopic", cache_dir=tmp_path, refresh=True)

    assert stale.releases == saved.releases
    assert stale.fetched_at == saved.fetched_at
    assert stale.stale is True
    assert "offline" in stale.warning


def test_catalog_without_cache_reports_actionable_error(monkeypatch, tmp_path):
    monkeypatch.setattr(catalog.fetch, "http_get", lambda url: (_ for _ in ()).throw(RuntimeError("offline")))

    with pytest.raises(catalog.CatalogUnavailableError, match="internet|conexión"):
        catalog.get_catalog("nopic", cache_dir=tmp_path)


def test_corrupt_catalog_cache_is_ignored_and_replaced(monkeypatch, tmp_path):
    (tmp_path / "catalog-nopic.json").write_text("no json", encoding="utf-8")
    monkeypatch.setattr(catalog.fetch, "http_get", lambda url: LISTING.encode())

    snapshot = catalog.get_catalog("nopic", cache_dir=tmp_path)

    assert snapshot.releases
    assert json.loads((tmp_path / "catalog-nopic.json").read_text(encoding="utf-8"))["version"] == 1


def test_language_names_are_localized_cached_and_map_simple(monkeypatch, tmp_path):
    calls = []

    def fake_http_get(url):
        calls.append(url)
        return json.dumps(LANGUAGE_RESPONSE, ensure_ascii=False).encode()

    monkeypatch.setattr(catalog.fetch, "http_get", fake_http_get)

    names = catalog.get_language_names("es", cache_dir=tmp_path)
    again = catalog.get_language_names("es", cache_dir=tmp_path)
    params = urllib.parse.parse_qs(urllib.parse.urlparse(calls[0]).query)

    assert names == again
    assert names["simple"] == "inglés sencillo"
    assert params["siinlanguagecode"] == ["es"]
    assert len(calls) == 1


def test_language_name_falls_back_to_code():
    assert catalog.language_name("xx-unknown", "es", {}) == "xx-unknown"


def test_name_api_response_rejects_malformed_data(monkeypatch, tmp_path):
    monkeypatch.setattr(catalog.fetch, "http_get", lambda url: b'{"query":{"languages":"bad"}}')

    with pytest.raises(catalog.CatalogUnavailableError, match="nombres de idiomas"):
        catalog.get_language_names("en", cache_dir=tmp_path)


def test_catalog_parser_result_type_is_the_shared_zim_release():
    release = zim.parse_catalog_listing(LISTING, "nopic")[0]
    assert isinstance(release, zim.ZimRelease)
