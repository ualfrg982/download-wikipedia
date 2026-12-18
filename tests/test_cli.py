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

    def fake_run(lang, database, *, progress):
        calls.update(lang=lang, database=database, progress=progress)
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


def test_serve_accepts_open_flag(monkeypatch, test_zim):
    import download_wikipedia.server as server

    called = {}

    def fake_serve(path, host, port, open_browser=False):
        called.update(path=path, host=host, port=port, open_browser=open_browser)

    monkeypatch.setattr(server, "serve_forever", fake_serve)
    assert run("serve", str(test_zim), "--open") == 0
    assert called["open_browser"] is True
