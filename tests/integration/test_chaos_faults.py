"""T4c/T4d guasti: Annulla a raffica, cartella d'uscita che cede, GPU e
memoria che cedono, due istanze. Stessi criteri di test_chaos.py:
nessun parziale, nessun processo orfano, un messaggio che dice cosa fare."""

from __future__ import annotations

import os
import shutil
import subprocess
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


def _bridge(monkeypatch: pytest.MonkeyPatch, *flags: str):
    from stemforge.ui import bridge

    command = [sys.executable, str(CHILD), *flags]
    monkeypatch.setattr(bridge, "worker_command", lambda: command)
    worker = bridge.WorkerBridge()
    events: dict[str, list] = {name: [] for name in ("started", "done", "failed", "cancelled", "warning")}
    worker.started.connect(events["started"].append)
    worker.done.connect(lambda out_dir, _manifest: events["done"].append(out_dir))
    worker.failed.connect(lambda message, _detail: events["failed"].append(message))
    worker.cancelled.connect(lambda: events["cancelled"].append(True))
    worker.warning.connect(events["warning"].append)
    return worker, events


def _start(worker, source: Path, out: Path) -> None:
    from stemforge.model.job import SeparationJob
    from stemforge.model.stem import StemKind

    worker.start_job(SeparationJob(source=source, wanted=(StemKind.VOCALS,),
                                   quality="balanced", out_dir=out))


def _wait_until_finished(*workers) -> None:
    deadline = time.monotonic() + 14
    while any(w.running for w in workers):  # running cade solo a processo morto
        assert time.monotonic() < deadline, "il worker non è mai finito"
        QTest.qWait(10)


# -- T4c ----------------------------------------------------------------------


@pytest.mark.parametrize("point", ["immediate", "loading", "inference"])
def test_cancel_pressed_50_times(qapp, tmp_path: Path, mix_44k: Path,
                                 monkeypatch: pytest.MonkeyPatch, point):
    worker, events = _bridge(monkeypatch)

    def hammer(*_args) -> None:
        if worker.running and not events["cancelled"]:
            for _ in range(50):
                worker.cancel()

    if point == "loading":
        worker.started.connect(hammer)  # subito dopo Started si caricano i modelli
    elif point == "inference":
        worker.progress.connect(lambda value: value > 0.3 and hammer())
    out = tmp_path / "out"
    out.mkdir()
    _start(worker, mix_44k, out)
    if point == "immediate":
        hammer()  # prima ancora che il figlio parta
    _wait_until_finished(worker)

    assert events["cancelled"] == [True]  # uno solo, non 50
    assert events["failed"] == [] and events["done"] == []
    assert list(out.iterdir()) == []


def _deny_new_folders(path: Path):
    if os.name == "nt":
        # su Windows l'attributo sola lettura non vale per le cartelle: serve un'ACL
        subprocess.run(["icacls", str(path), "/deny", "*S-1-1-0:(AD)"], check=True,
                       capture_output=True)
        return lambda: subprocess.run(["icacls", str(path), "/remove:d", "*S-1-1-0"],
                                      check=True, capture_output=True)
    path.chmod(0o555)
    return lambda: path.chmod(0o755)


def test_read_only_out_dir(qapp, tmp_path: Path, mix_44k: Path, monkeypatch: pytest.MonkeyPatch):
    worker, events = _bridge(monkeypatch)
    out = tmp_path / "out"
    out.mkdir()
    restore = _deny_new_folders(out)
    try:
        _start(worker, mix_44k, out)
        _wait_until_finished(worker)
    finally:
        restore()
    assert list(out.iterdir()) == []
    # dice QUALE cartella non va, non "riprova" (riprovare non serve)
    assert len(events["failed"]) == 1 and str(out) in events["failed"][0]


def test_out_dir_deleted_mid_job(qapp, tmp_path: Path, mix_44k: Path,
                                 monkeypatch: pytest.MonkeyPatch):
    worker, events = _bridge(monkeypatch, "--slow-write")
    out = tmp_path / "out"

    def delete_out(_label: str, index: int, count: int) -> None:
        if index == count and count > 1:  # fase di scrittura: la cartella sparisce
            shutil.rmtree(out)

    worker.phase.connect(delete_out)
    out.mkdir()
    _start(worker, mix_44k, out)
    _wait_until_finished(worker)

    assert events["started"], "il job non è nemmeno partito: il test non prova niente"
    assert not out.exists()  # nessuno l'ha ricreata con dentro mezzo risultato
    assert len(events["failed"]) == 1 and str(out) in events["failed"][0]


# -- T4d ----------------------------------------------------------------------


@pytest.mark.parametrize("flags", [("--accel-fails",), ("--oom",), ("--accel-fails", "--oom")])
def test_accelerator_and_memory_failures(qapp, tmp_path: Path, mix_44k: Path,
                                         monkeypatch: pytest.MonkeyPatch, flags):
    from stemforge.engine import device

    device.save_verdict("cuda", True, "validato")  # dichiarata buona dalla calibrazione
    worker, events = _bridge(monkeypatch, *flags)
    out = tmp_path / "out"
    out.mkdir()
    _start(worker, mix_44k, out)
    _wait_until_finished(worker)

    if "--oom" in flags:
        assert events["done"] == [] and list(out.iterdir()) == []
        assert len(events["failed"]) == 1 and "memor" in events["failed"][0].lower()
    else:
        assert events["failed"] == [] and len(events["done"]) == 1
        assert any("CPU" in w for w in events["warning"])  # l'utente sa del ripiego
        assert [p.name for p in out.iterdir()] == ["brano"]
        assert (out / "brano" / "manifest.json").exists()
    if "--accel-fails" in flags:
        assert device.load_verdict("cuda") is False  # il job dopo parte su CPU


def test_two_instances_same_out_dir(qapp, tmp_path: Path, mix_44k: Path,
                                    monkeypatch: pytest.MonkeyPatch):
    # nessun lock di istanza singola nell'app: due bridge = due finestre aperte
    first, first_events = _bridge(monkeypatch)
    second, second_events = _bridge(monkeypatch)
    out = tmp_path / "out"
    out.mkdir()
    _start(first, mix_44k, out)
    _start(second, mix_44k, out)
    _wait_until_finished(first, second)

    assert first_events["failed"] == [] and second_events["failed"] == []
    dirs = sorted(first_events["done"] + second_events["done"])
    assert len(set(dirs)) == 2, "un job ha scritto sopra all'altro"
    assert all((Path(d) / "manifest.json").exists() for d in dirs)
