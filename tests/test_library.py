import json

from download_wikipedia.library import discover_downloads
from download_wikipedia.manifest import Manifest, write_manifest
from download_wikipedia.naming import output_name


def _write_download(root, lang="es", flavor="nopic", content=b"zim data"):
    folder = root / output_name(lang)
    folder.mkdir(parents=True)
    path = folder / f"wikipedia_{lang}_all_{flavor}_2026-10.zim"
    path.write_bytes(content)
    write_manifest(folder, Manifest(
        lang=lang, flavor=flavor, zim_file=path.name, source_url="https://example.test/a.zim",
        release_date="2026-10", size_bytes=len(content), sha256_verified=True,
        downloaded_at="2026-12-19T10:00:00+00:00",
    ))
    return folder, path


def test_discovers_manifest_backed_download(tmp_path):
    folder, zim_path = _write_download(tmp_path)

    result = discover_downloads(tmp_path)

    assert len(result) == 1
    entry = result[0]
    assert entry.lang == "es"
    assert entry.flavor == "nopic"
    assert entry.folder == folder
    assert entry.zim_path == zim_path
    assert entry.size_bytes == len(b"zim data")
    assert entry.downloaded_at == "2026-12-19T10:00:00+00:00"
    assert entry.status == "downloaded"


def test_discovers_selected_wikipedia_folder_directly(tmp_path):
    folder, zim_path = _write_download(tmp_path)

    result = discover_downloads(folder)

    assert len(result) == 1
    assert result[0].folder == folder
    assert result[0].zim_path == zim_path


def test_discovers_partial_file_without_manifest(tmp_path):
    folder = tmp_path / "WIKIPEDIA_SIMPLE"
    folder.mkdir()
    partial = folder / "wikipedia_en-simple_all_mini_2026-09.zim.part"
    partial.write_bytes(b"first bytes")

    result = discover_downloads(tmp_path)

    assert len(result) == 1
    assert (result[0].lang, result[0].flavor, result[0].release_date) == (
        "simple", "mini", "2026-09"
    )
    assert result[0].status == "partial"
    assert result[0].size_bytes == len(b"first bytes")
    assert result[0].zim_path is None


def test_ignores_corrupt_or_unverifiable_downloads(tmp_path):
    broken = tmp_path / "WIKIPEDIA_ES"
    broken.mkdir()
    (broken / "manifest.json").write_text("{broken", encoding="utf-8")
    orphan = tmp_path / "WIKIPEDIA_FR"
    orphan.mkdir()
    (orphan / "wikipedia_fr_all_nopic_2026-10.zim").write_bytes(b"orphan")
    mismatch, zim_path = _write_download(tmp_path, lang="de")
    payload = json.loads((mismatch / "manifest.json").read_text(encoding="utf-8"))
    payload["size_bytes"] += 1
    (mismatch / "manifest.json").write_text(json.dumps(payload), encoding="utf-8")

    assert discover_downloads(tmp_path) == []


def test_rejects_manifest_path_traversal(tmp_path):
    folder, _ = _write_download(tmp_path)
    payload = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    payload["zim_file"] = "../outside.zim"
    (folder / "manifest.json").write_text(json.dumps(payload), encoding="utf-8")

    assert discover_downloads(tmp_path) == []


def test_rejects_windows_manifest_path_traversal_on_linux(tmp_path):
    folder, _ = _write_download(tmp_path)
    payload = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    payload["zim_file"] = r"..\outside.zim"
    (folder / "manifest.json").write_text(json.dumps(payload), encoding="utf-8")

    assert discover_downloads(tmp_path) == []


def test_scans_only_directories_with_expected_prefix_and_handles_missing_root(tmp_path):
    unrelated = tmp_path / "not-wikipedia"
    unrelated.mkdir()
    (unrelated / "wikipedia_es_all_nopic_2026-10.zim.part").write_bytes(b"x")

    assert discover_downloads(tmp_path) == []
    assert discover_downloads(tmp_path / "missing") == []
    assert discover_downloads("") == []
