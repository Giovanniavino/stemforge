"""Batch: più file nella stessa coda girano tutti (QProcess vero, worker finto)."""

from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QTest  # noqa: E402
from test_ui_support import make_window, qapp, wait_for_probe  # noqa: E402,F401

CHILD = Path(__file__).parent / "ui_job_child.py"


def test_batch_runs_every_file(qapp, tmp_path: Path, mix_44k: Path,
                               monkeypatch: pytest.MonkeyPatch):
    from stemforge.ui import bridge

    monkeypatch.setattr(bridge, "worker_command", lambda: [sys.executable, str(CHILD)])
    second = shutil.copy(mix_44k, tmp_path / "secondo.wav")
    window = make_window(qapp, tmp_path)
    done: list[str] = []
    failed: list[str] = []
    window._bridge.done.connect(lambda out_dir, _m: done.append(Path(out_dir).name))
    window._bridge.failed.connect(lambda message, detail: failed.append(detail))

    window._on_files([mix_44k, Path(second)])
    wait_for_probe(window)
    window._picker.request_start()
    deadline = time.monotonic() + 60
    while len(done) + len(failed) < 2:
        assert time.monotonic() < deadline, f"batch fermo: done={done} failed={failed}"
        QTest.qWait(10)
    window.close()

    assert not failed
    assert sorted(done) == ["brano", "secondo"]


CRASH_CHILD = """
import sys
from pathlib import Path
from stemforge.worker import protocol
out = Path(sys.argv[1])
out.mkdir()
(out / "vocals.wav").write_bytes(b"mezzo")
protocol.write_message(sys.stdout, protocol.Started(out_dir=str(out)))
sys.exit(1)  # crash duro: niente Done, niente Error
"""


def test_hard_crash_removes_partial_folder(qapp, tmp_path: Path, mix_44k: Path,
                                           monkeypatch: pytest.MonkeyPatch):
    from stemforge.model.job import SeparationJob
    from stemforge.model.stem import StemKind
    from stemforge.ui import bridge

    partial = tmp_path / "out" / "brano"
    monkeypatch.setattr(bridge, "worker_command",
                        lambda: [sys.executable, "-c", CRASH_CHILD, str(partial)])
    worker = bridge.WorkerBridge()
    failed: list[str] = []
    worker.failed.connect(lambda message, detail: failed.append(detail))
    (tmp_path / "out").mkdir()
    worker.start_job(SeparationJob(source=mix_44k, wanted=(StemKind.VOCALS,), quality="balanced",
                                   out_dir=tmp_path / "out"))
    deadline = time.monotonic() + 30
    while not failed:
        assert time.monotonic() < deadline, "il crash non è mai arrivato"
        QTest.qWait(10)

    assert "exit code 1" in failed[0]
    assert not partial.exists()
