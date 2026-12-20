import json

from download_wikipedia.library import delete_download, discover_downloads
from download_wikipedia.manifest import Manifest, write_manifest
from download_wikipedia.naming import output_name


def _write_download(root, lang="es", flavor="nopic", content=b"zim data"):
    folder = root / output_name(lang, flavor)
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


def test_discovers_legacy_folder_name(tmp_path):
    folder = tmp_path / "WIKIPEDIA_ES"
    folder.mkdir()
    path = folder / "wikipedia_es_all_nopic_2026-10.zim"
    path.write_bytes(b"old format")
    write_manifest(folder, Manifest(
        lang="es", flavor="nopic", zim_file=path.name, source_url="https://example.test/a.zim",
        release_date="2026-10", size_bytes=path.stat().st_size, sha256_verified=True,
    ))

    assert discover_downloads(tmp_path)[0].folder == folder


def test_delete_complete_removes_empty_edition_folder_but_keeps_library_root(tmp_path):
    folder, zim_path = _write_download(tmp_path / "Colección")

    result = delete_download(discover_downloads(tmp_path)[0], tmp_path)

    assert result.folder_removed
    assert not zim_path.exists()
    assert not (folder / "manifest.json").exists()
    assert (tmp_path / "Colección").is_dir()


def test_delete_keeps_edition_folder_when_it_contains_unrelated_files(tmp_path):
    folder, zim_path = _write_download(tmp_path)
    unrelated = folder / "not-owned.txt"
    unrelated.write_text("keep", encoding="utf-8")

    result = delete_download(discover_downloads(tmp_path)[0], tmp_path)

    assert not result.folder_removed
    assert unrelated.read_text(encoding="utf-8") == "keep"
    assert folder.is_dir()
    assert not zim_path.exists()


def test_delete_never_removes_selected_download_root(tmp_path):
    folder, zim_path = _write_download(tmp_path)

    result = delete_download(discover_downloads(folder)[0], folder)

    assert not result.folder_removed
    assert folder.is_dir()
    assert not zim_path.exists()


def test_delete_partial_removes_only_selected_partial(tmp_path):
    folder = tmp_path / "WIKIPEDIA_ES_mini"
    folder.mkdir()
    selected = folder / "wikipedia_es_all_mini_2026-10.zim.part"
    selected.write_bytes(b"part")
    other = folder / "wikipedia_es_all_mini_2026-09.zim.part"
    other.write_bytes(b"other")
    entry = next(item for item in discover_downloads(tmp_path) if item.release_date == "2026-10")

    result = delete_download(entry, tmp_path)

    assert not result.folder_removed
    assert not selected.exists()
    assert other.exists()
    assert folder.is_dir()


def test_discovers_and_deletes_standalone_zim_without_touching_parent(tmp_path):
    zim = tmp_path / "wikipedia_es_all_mini_2026-10.zim"
    zim.write_bytes(b"standalone")
    unrelated = tmp_path / "keep.txt"
    unrelated.write_text("keep", encoding="utf-8")

    entries = discover_downloads(tmp_path)
    assert len(entries) == 1 and entries[0].status == "standalone"
    result = delete_download(entries[0], tmp_path)

    assert zim.exists() is False
    assert unrelated.exists()
    assert tmp_path.is_dir()
    assert not result.folder_removed


def test_delete_standalone_never_removes_its_container_folder(tmp_path):
    container = tmp_path / "misc"
    container.mkdir()
    zim = container / "wikipedia_es_all_mini_2026-10.zim"
    zim.write_bytes(b"standalone")
    entry = discover_downloads(container)[0]

    result = delete_download(entry, tmp_path)

    assert not result.folder_removed
    assert not zim.exists()
    assert container.is_dir()


def test_delete_rejects_download_folder_outside_selected_root(tmp_path):
    folder, zim_path = _write_download(tmp_path / "outside")
    entry = discover_downloads(folder)[0]

    try:
        delete_download(entry, tmp_path / "somewhere-else")
    except ValueError as error:
        assert "ubicación seleccionada" in str(error)
    else:
        raise AssertionError("se aceptó una ruta fuera de la biblioteca")
    assert zim_path.exists()


def test_discovers_selected_wikipedia_folder_directly(tmp_path):
    folder, zim_path = _write_download(tmp_path)

    result = discover_downloads(folder)

    assert len(result) == 1
    assert result[0].folder == folder
    assert result[0].zim_path == zim_path


def test_discovers_multiple_variant_folders_recursively_two_levels(tmp_path):
    nopic, _ = _write_download(tmp_path / "Colección", flavor="nopic")
    mini, _ = _write_download(tmp_path / "Colección" / "pruebas", flavor="mini")
    too_deep, _ = _write_download(tmp_path / "Colección" / "pruebas" / "otra", flavor="mini")

    result = discover_downloads(tmp_path)

    assert {(item.lang, item.flavor) for item in result} == {("es", "nopic"), ("es", "mini")}
    assert {item.folder for item in result} == {nopic, mini}
    assert too_deep not in {item.folder for item in result}


def test_discovers_partial_file_without_manifest(tmp_path):
    folder = tmp_path / "WIKIPEDIA_SIMPLE_mini"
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
