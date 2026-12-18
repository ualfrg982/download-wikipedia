import json

from download_wikipedia import cli
from tests.conftest import publish


def run(*argv):
    return cli.main(list(argv))


def test_download_creates_named_folder(mirror, tmp_path, capsys):
    root, base = mirror
    publish(root, "wikipedia_es_all_nopic_2025-08.zim", b"zimdata" * 500)
    dest = tmp_path / "datos"
    code = run("download", "--lang", "es", "--dest", str(dest), "--yes", "--base-url", base)
    assert code == 0
    folder = dest / "WIKIPEDIA_ES"
    assert (folder / "wikipedia_es_all_nopic_2025-08.zim").is_file()
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["lang"] == "es" and manifest["flavor"] == "nopic" and manifest["sha256_verified"] is True


def test_dry_run_downloads_nothing(mirror, tmp_path):
    root, base = mirror
    publish(root, "wikipedia_en_all_nopic_2025-08.zim", b"x" * 100)
    assert run("download", "--lang", "en", "--dest", str(tmp_path), "--dry-run", "--base-url", base) == 0
    assert not (tmp_path / "WIKIPEDIA_EN").exists()


def test_size_limit(mirror, tmp_path, capsys):
    root, base = mirror
    publish(root, "wikipedia_es_all_nopic_2025-08.zim", b"x" * 5000)
    code = run("download", "--lang", "es", "--dest", str(tmp_path), "--max-size-gb", "0.000001", "--yes", "--base-url", base)
    assert code == 1 and "supera el límite" in capsys.readouterr().err


def test_unknown_language(mirror, tmp_path, capsys):
    _, base = mirror
    assert run("download", "--lang", "zz", "--dest", str(tmp_path), "--yes", "--base-url", base) == 1


def test_invalid_language(tmp_path, capsys):
    assert run("download", "--lang", "../x", "--dest", str(tmp_path)) == 1


def test_crawl_mode_runs_and_uses_sqlite_destination(monkeypatch, tmp_path, capsys):
    from download_wikipedia.sources import crawl

    calls = {}
    result = crawl.CrawlDownloadResult(total=2, downloaded=2, failed=0)

    def fake_run(lang, database, *, progress, categories=None, depth=1):
        calls.update(lang=lang, database=database, progress=progress, categories=categories, depth=depth)
        progress(2, 2)
        return result

    monkeypatch.setattr(crawl, "run", fake_run)

    assert run("download", "--lang", "es", "--mode", "crawl", "--dest", str(tmp_path), "--yes") == 0
    assert calls["lang"] == "es"
    assert calls["database"] == tmp_path.resolve() / "WIKIPEDIA_ES" / "crawl.sqlite3"
    assert "Descargadas: 2; con error: 0." in capsys.readouterr().out


def test_crawl_mode_dry_run_does_not_create_database(tmp_path, capsys):
    destination = tmp_path / "wikis"
    assert run(
        "download", "--lang", "es", "--mode", "crawl", "--dest", str(destination), "--dry-run"
    ) == 0
    assert not destination.exists()
    assert "dry-run" in capsys.readouterr().out


def test_crawl_mode_accepts_repeated_categories_and_depth(monkeypatch, tmp_path):
    from download_wikipedia.sources import crawl

    calls = {}
    monkeypatch.setattr(crawl, "run", lambda lang, database, **kwargs: (
        calls.update(lang=lang, database=database, **kwargs), crawl.CrawlDownloadResult(0, 0, 0)
    )[1])
    assert run("download", "--lang", "es", "--mode", "crawl", "--category", "Física",
               "--category", "Historia", "--depth", "0", "--dest", str(tmp_path), "--yes") == 0
    assert calls["categories"] == ["Física", "Historia"]
    assert calls["depth"] == 0


def test_depth_requires_crawl_category(tmp_path):
    assert run("download", "--lang", "es", "--depth", "2", "--dry-run", "--dest", str(tmp_path)) == 1


def _write_zim_manifest(folder, filename, release_date):
    from download_wikipedia.manifest import Manifest, write_manifest

    folder.mkdir(parents=True, exist_ok=True)
    (folder / filename).write_bytes(b"old ZIM data")
    write_manifest(folder, Manifest(
        lang="es", flavor="nopic", zim_file=filename,
        source_url=f"https://example.test/{filename}", release_date=release_date,
        size_bytes=len(b"old ZIM data"), sha256_verified=True,
    ))


def test_update_downloads_new_release_and_keeps_old_zim(mirror, tmp_path, capsys):
    root, base = mirror
    old_name = "wikipedia_es_all_nopic_2025-08.zim"
    new_name = "wikipedia_es_all_nopic_2025-09.zim"
    folder = tmp_path / "WIKIPEDIA_ES"
    _write_zim_manifest(folder, old_name, "2025-08")
    publish(root, old_name, b"old ZIM data")
    publish(root, new_name, b"new ZIM data" * 10)

    assert run("update", str(folder), "--yes", "--base-url", base) == 0

    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["release_date"] == "2025-09"
    assert manifest["zim_file"] == new_name
    assert (folder / old_name).is_file() and (folder / new_name).is_file()
    assert "Actualizada" in capsys.readouterr().out


def test_update_dry_run_does_not_modify_folder(mirror, tmp_path, capsys):
    root, base = mirror
    old_name = "wikipedia_es_all_nopic_2025-08.zim"
    new_name = "wikipedia_es_all_nopic_2025-09.zim"
    folder = tmp_path / "WIKIPEDIA_ES"
    _write_zim_manifest(folder, old_name, "2025-08")
    publish(root, new_name, b"new data")
    before_manifest = (folder / "manifest.json").read_bytes()

    assert run("update", str(folder), "--dry-run", "--base-url", base) == 0

    assert (folder / "manifest.json").read_bytes() == before_manifest
    assert not (folder / new_name).exists()
    assert "dry-run" in capsys.readouterr().out


def test_update_reports_no_new_release(mirror, tmp_path, capsys):
    root, base = mirror
    filename = "wikipedia_es_all_nopic_2025-08.zim"
    folder = tmp_path / "WIKIPEDIA_ES"
    _write_zim_manifest(folder, filename, "2025-08")
    publish(root, filename, b"old ZIM data")

    assert run("update", str(folder), "--base-url", base) == 0

    assert "ya está actualizada" in capsys.readouterr().out


def test_update_requires_manifest(tmp_path, capsys):
    assert run("update", str(tmp_path / "WIKIPEDIA_ES")) == 1
    assert "manifest.json" in capsys.readouterr().err


def test_serve_accepts_open_flag(monkeypatch, test_zim):
    import download_wikipedia.server as server

    called = {}

    def fake_serve(path, host, port, open_browser=False):
        called.update(path=path, host=host, port=port, open_browser=open_browser)

    monkeypatch.setattr(server, "serve_forever", fake_serve)
    assert run("serve", str(test_zim), "--open") == 0
    assert called["open_browser"] is True
