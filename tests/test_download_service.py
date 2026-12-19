import threading

import pytest

from download_wikipedia import fetch
from download_wikipedia.download_service import DownloadProgress, download_release
from download_wikipedia.sources.zim import ZimRelease
from tests.conftest import publish


def _release(base: str, filename: str = "service.zim") -> ZimRelease:
    return ZimRelease(filename, base + filename, "2026-10", "mini", "es")


def test_service_reports_progress_and_returns_result(mirror, tmp_path):
    root, base = mirror
    payload = b"zim contents" * 100
    publish(root, "service.zim", payload)
    events: list[DownloadProgress] = []

    result = download_release(
        _release(base), tmp_path, len(payload), on_progress=events.append
    )

    assert result.path.read_bytes() == payload
    assert result.size_bytes == len(payload)
    assert result.sha256_verified
    assert events[-1].downloaded_bytes == len(payload)
    assert events[-1].fraction == 1


def test_service_queries_exact_size_if_not_provided(mirror, tmp_path, monkeypatch):
    root, base = mirror
    payload = b"exact size" * 100
    publish(root, "service.zim", payload)
    calls = []
    remote_size = fetch.remote_size

    def observe_size(url):
        calls.append(url)
        return remote_size(url)

    monkeypatch.setattr(fetch, "remote_size", observe_size)
    result = download_release(_release(base), tmp_path)

    assert calls == [base + "service.zim"]
    assert result.size_bytes == len(payload)


def test_service_rejects_file_over_configured_limit(tmp_path, monkeypatch):
    release = _release("https://example.test/")
    monkeypatch.setattr(fetch, "fetch_sha256", lambda _: pytest.fail("no debe pedir SHA"))

    with pytest.raises(RuntimeError, match="supera el límite"):
        download_release(release, tmp_path, expected_size=1, max_size_gb=0)


def test_service_cancel_deletes_partial(mirror, tmp_path):
    root, base = mirror
    publish(root, "service.zim", b"x" * (3 << 20))
    cancel = threading.Event()
    destination = tmp_path / "service.zim"

    def cancel_after_block(event: DownloadProgress) -> None:
        if event.downloaded_bytes:
            cancel.set()

    with pytest.raises(fetch.DownloadCancelled):
        download_release(
            _release(base), tmp_path, 3 << 20, on_progress=cancel_after_block,
            cancel_event=cancel,
        )

    assert not destination.exists()
    assert not destination.with_name(destination.name + ".part").exists()


def test_service_cleans_partial_after_failure(tmp_path, monkeypatch):
    release = _release("https://example.test/")
    destination = tmp_path / release.filename
    part = destination.with_name(destination.name + ".part")
    part.write_bytes(b"partial")
    monkeypatch.setattr("download_wikipedia.download_service.fetch.fetch_sha256", lambda _: None)

    def fail(*args, **kwargs):
        raise RuntimeError("network failure")

    monkeypatch.setattr("download_wikipedia.download_service.fetch.download_file", fail)
    with pytest.raises(RuntimeError, match="network failure"):
        download_release(release, tmp_path)

    assert not part.exists()


def test_cli_adapter_preserves_partial_after_cancel(mirror, tmp_path):
    root, base = mirror
    publish(root, "service.zim", b"x" * (3 << 20))
    cancel = threading.Event()
    release = _release(base)

    def stop(event: DownloadProgress) -> None:
        if event.downloaded_bytes:
            cancel.set()

    with pytest.raises(fetch.DownloadCancelled):
        download_release(release, tmp_path, 3 << 20, on_progress=stop, cancel_event=cancel,
                         keep_partial=True)

    partial = tmp_path / (release.filename + ".part")
    assert 0 < partial.stat().st_size < 3 << 20
