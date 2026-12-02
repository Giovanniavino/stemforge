"""T4 guasti: il worker ucciso da fuori (non annullato) in punti diversi del job."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QTest  # noqa: E402
from test_ui_support import qapp  # noqa: E402,F401

CHILD = Path(__file__).parent / "ui_job_child.py"

pytestmark = pytest.mark.chaos


@pytest.mark.parametrize("point", ["loading", "inference", "writing", "cleanup"])
def test_killed_worker_leaves_nothing_behind(qapp, tmp_path: Path, mix_44k: Path,
                                             monkeypatch: pytest.MonkeyPatch, point):
    from stemforge.model.job import SeparationJob
    from stemforge.model.stem import StemKind
    from stemforge.ui import bridge

    command = [sys.executable, str(CHILD), "--slow-write"]
    monkeypatch.setattr(bridge, "worker_command", lambda: command)
    worker = bridge.WorkerBridge()
    started: list[str] = []
    failed: list[str] = []
    worker.started.connect(started.append)
    worker.failed.connect(lambda message, detail: failed.append(message))

    def kill_at_loading(_out_dir: str) -> None:
        worker._process.kill()  # subito dopo Started: è dove si caricano i modelli

    def kill_at_inference(value: float) -> None:
        if value > 0.3 and worker._process is not None:
            worker._process.kill()

    def kill_at_writing(_label: str, index: int, count: int) -> None:
        if index == count and count > 1:  # la fase di scrittura è l'ultima (assemble.py)
            worker._process.kill()

    def kill_at_cleanup(_label: str, index: int, count: int) -> None:
        if index == count and count > 1:
            # stem già su disco, manifest non ancora: sembra un risultato valido
            deadline = time.monotonic() + 10
            while not list(Path(started[0]).glob("*.wav")):
                assert time.monotonic() < deadline, "gli stem non sono mai stati scritti"
                QTest.qWait(10)
            worker._process.kill()

    kill = {"loading": kill_at_loading, "inference": kill_at_inference,
            "writing": kill_at_writing, "cleanup": kill_at_cleanup}[point]
    signal = {"loading": worker.started, "inference": worker.progress}.get(point, worker.phase)
    signal.connect(kill)
    out = tmp_path / "out"
    out.mkdir()
    worker.start_job(SeparationJob(source=mix_44k, wanted=(StemKind.VOCALS,),
                                   quality="balanced", out_dir=out))
    deadline = time.monotonic() + 30
    while not failed:
        assert time.monotonic() < deadline, "il kill non è mai diventato un errore"
        QTest.qWait(10)

    assert started, "ucciso prima di allocare la cartella: il test non prova niente"
    assert not worker.running  # nessun processo orfano tenuto dal bridge
    assert list(out.iterdir()) == []  # nessun parziale
    assert failed[0]  # un messaggio per l'utente, non un vuoto
