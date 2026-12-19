import hashlib
import threading

import pytest

from download_wikipedia import fetch
from tests.conftest import publish


def test_url_to_filename():
    assert fetch.url_to_filename("https://es.wikipedia.org/wiki/Alan_Turing") == "Alan_Turing.html"
    assert fetch.url_to_filename("https://es.wikipedia.org/wiki/AC%2FDC") == "AC_DC.html"
    assert fetch.url_to_filename("https://es.wikipedia.org/wiki/Espa%C3%B1a") == "España.html"


def test_download_and_sha(mirror, tmp_path):
    root, base = mirror
    data = b"0123456789" * 1000
    publish(root, "a.zim", data)
    sha = fetch.fetch_sha256(base + "a.zim")
    assert sha == hashlib.sha256(data).hexdigest()
    out = fetch.download_file(base + "a.zim", tmp_path / "out" / "a.zim", expected_size=len(data), expected_sha256=sha, progress=False)
    assert out.read_bytes() == data
    assert not (tmp_path / "out" / "a.zim.part").exists()


def test_resume_from_partial(mirror, tmp_path):
    root, base = mirror
    data = bytes(range(256)) * 400
    publish(root, "b.zim", data)
    dest = tmp_path / "b.zim"
    (tmp_path / "b.zim.part").write_bytes(data[:5000])  # descarga interrumpida
    fetch.download_file(base + "b.zim", dest, expected_size=len(data), expected_sha256=hashlib.sha256(data).hexdigest(), progress=False)
    assert dest.read_bytes() == data


def test_sha_mismatch_deletes_part(mirror, tmp_path):
    root, base = mirror
    publish(root, "c.zim", b"abc" * 100)
    with pytest.raises(RuntimeError):
        fetch.download_file(base + "c.zim", tmp_path / "c.zim", expected_sha256="0" * 64, progress=False)
    assert not (tmp_path / "c.zim").exists() and not (tmp_path / "c.zim.part").exists()


def test_missing_sha_returns_none(mirror):
    root, base = mirror
    publish(root, "d.zim", b"x", with_sha=False)
    assert fetch.fetch_sha256(base + "d.zim") is None


def test_remote_size(mirror):
    root, base = mirror
    publish(root, "e.zim", b"x" * 123)
    assert fetch.remote_size(base + "e.zim") == 123


def test_download_file_reports_structured_progress(mirror, tmp_path):
    root, base = mirror
    data = b"x" * (2 << 20)
    publish(root, "progress.zim", data)
    events = []

    fetch.download_file(
        base + "progress.zim", tmp_path / "progress.zim", expected_size=len(data),
        progress=False, on_progress=lambda done, total: events.append((done, total)),
    )

    assert events
    assert events[-1] == (len(data), len(data))
    assert all(0 <= done <= len(data) and total == len(data) for done, total in events)


def test_download_file_cancels_and_preserves_partial_by_default(mirror, tmp_path):
    root, base = mirror
    data = b"x" * (3 << 20)
    publish(root, "cancel.zim", data)
    cancel = threading.Event()

    def cancel_after_first_block(done, total):
        if done:
            cancel.set()

    dest = tmp_path / "cancel.zim"
    with pytest.raises(fetch.DownloadCancelled):
        fetch.download_file(
            base + "cancel.zim", dest, expected_size=len(data), progress=False,
            on_progress=cancel_after_first_block, cancel_event=cancel,
        )

    assert not dest.exists()
    assert 0 < dest.with_name(dest.name + ".part").stat().st_size < len(data)


def test_download_file_cancels_before_network_request(tmp_path):
    cancel = threading.Event()
    cancel.set()

    with pytest.raises(fetch.DownloadCancelled):
        fetch.download_file("http://invalid.example/file", tmp_path / "file", cancel_event=cancel)

    assert not (tmp_path / "file.part").exists()
