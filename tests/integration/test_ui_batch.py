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
