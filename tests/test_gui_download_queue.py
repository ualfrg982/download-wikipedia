import threading
import time
import json

import download_wikipedia.gui_download_queue as queue_module
from download_wikipedia import fetch
from download_wikipedia.fetch import DownloadCancelled
from download_wikipedia.download_service import DownloadResult
from download_wikipedia.gui_download_queue import DownloadJob, SerialDownloadQueue
from download_wikipedia.sources.zim import ZimRelease


def test_queue_runs_jobs_serially_in_fifo_order():
    gate = threading.Event()
    active = 0
    maximum_active = 0
    order = []

    def run(job, cancel, emit):
        nonlocal active, maximum_active
        active += 1
        maximum_active = max(maximum_active, active)
        order.append(job.job_id)
        if job.job_id == "first":
            gate.wait(2)
        active -= 1

    queue = SerialDownloadQueue(run)
    queue.enqueue(DownloadJob("first", None, None, None, None))
    queue.enqueue(DownloadJob("second", None, None, None, None))
    deadline = time.monotonic() + 2
    while order != ["first"] and time.monotonic() < deadline:
        time.sleep(0.005)
    gate.set()
    assert queue.wait_idle(2)
    queue.close()
    assert order == ["first", "second"]
    assert maximum_active == 1


def test_cancel_queued_job_emits_cancelled_without_running():
    gate = threading.Event()
    started = threading.Event()
    ran = []
    events = []

    def run(job, cancel, emit):
        ran.append(job.job_id)
        started.set()
        gate.wait(2)

    queue = SerialDownloadQueue(run, events.append)
    queue.enqueue(DownloadJob("first", None, None, None, None))
    assert started.wait(1)
    queue.enqueue(DownloadJob("queued", None, None, None, None))
    assert queue.cancel("queued")
    assert any(event.job_id == "queued" and event.status == "cancelled" for event in events)
    gate.set()
    assert queue.wait_idle(2)
    queue.close()
    assert ran == ["first"]


def test_close_cancels_active_task_and_discards_waiting_tasks():
    started = threading.Event()
    events = []

    def run(job, cancel, emit):
        started.set()
        assert cancel.wait(2)
        raise fetch.DownloadCancelled("cancelled")

    queue = SerialDownloadQueue(run, events.append)
    queue.enqueue(DownloadJob("active", None, None, None, None))
    assert started.wait(1)
    queue.enqueue(DownloadJob("waiting", None, None, None, None))
    queue.close()
    assert queue.wait_idle(2)
    assert any(event.job_id == "active" and event.status == "cancelled" for event in events)
    assert any(event.job_id == "waiting" and event.status == "cancelled" for event in events)


def test_download_runner_writes_variant_folder_and_manifest(tmp_path, monkeypatch):
    release = ZimRelease("wikipedia_es_all_mini_2026-10.zim", "https://example.test/a.zim",
                         "2026-10", "mini", "es")
    job = DownloadJob("es:mini", release, tmp_path, None, 100)
    downloaded = tmp_path / "WIKIPEDIA_ES_mini" / release.filename
    downloaded.parent.mkdir()
    downloaded.write_bytes(b"zim")

    def fake_download(release, folder, expected_size, **kwargs):
        assert folder.name == "WIKIPEDIA_ES_mini"
        return DownloadResult(downloaded, 3, True)

    monkeypatch.setattr(queue_module, "download_release", fake_download)
    queue_module.SerialDownloadQueue._run_download(job, threading.Event(), lambda _event: None)

    manifest = json.loads((downloaded.parent / "manifest.json").read_text())
    assert (manifest["lang"], manifest["flavor"], manifest["size_bytes"]) == ("es", "mini", 3)


def test_cancelled_download_removes_partial_and_empty_edition_folder(tmp_path, monkeypatch):
    release = ZimRelease("wikipedia_es_all_mini_2026-10.zim", "https://example.test/a.zim",
                         "2026-10", "mini", "es")
    folder = tmp_path / "WIKIPEDIA_ES_mini"
    folder.mkdir()
    part = folder / (release.filename + ".part")
    part.write_bytes(b"partial")
    job = DownloadJob("es:mini", release, tmp_path, None, 100)

    def cancel(*args, **kwargs):
        part.unlink()
        raise DownloadCancelled("cancelled")

    monkeypatch.setattr(queue_module, "download_release", cancel)
    try:
        queue_module.SerialDownloadQueue._run_download(job, threading.Event(), lambda _event: None)
    except DownloadCancelled:
        pass
    else:
        raise AssertionError("la cancelación no se propagó")

    assert not part.exists()
    assert not folder.exists()
