"""T5: utenti simulati. Sequenze casuali (seme fisso) di gesti veri sulla
finestra, col worker finto in un QProcess vero; alla fine nessuna eccezione,
nessun worker vivo, nessuna cartella a metà."""

from __future__ import annotations

import os
import random
import shutil
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QTest  # noqa: E402
from test_ui_support import make_window, qapp  # noqa: E402,F401

CHILD = Path(__file__).parent / "ui_job_child.py"


@pytest.fixture()
def fake_worker(monkeypatch: pytest.MonkeyPatch):
    from stemforge.ui import bridge

    monkeypatch.setattr(bridge, "worker_command", lambda: [sys.executable, str(CHILD)])


@pytest.fixture()
def slot_errors(monkeypatch: pytest.MonkeyPatch) -> list[BaseException]:
    """Un'eccezione in uno slot Qt finisce in sys.excepthook, non nel test."""
    errors: list[BaseException] = []
    monkeypatch.setattr(sys, "excepthook", lambda _t, value, _tb: errors.append(value))
    return errors


def _wait(condition, timeout_s: float, what: str) -> None:
    deadline = time.monotonic() + timeout_s
    while not condition():
        assert time.monotonic() < deadline, what
        QTest.qWait(10)


def _partials(out: Path) -> list[Path]:
    """Cartelle di risultato senza manifest: sembrerebbero un risultato valido."""
    if not out.exists():
        return []
    return [d for d in out.iterdir() if d.is_dir() and not (d / "manifest.json").exists()]


def test_closing_the_window_mid_job_cancels_it(qapp, tmp_path: Path, mix_44k: Path,
                                               fake_worker, slot_errors):
    window = make_window(qapp, tmp_path)
    started: list[str] = []
    window._bridge.started.connect(started.append)
    window.open_files([mix_44k])
    _wait(lambda: window._probing is None, 10, "la durata non è mai arrivata")
    window._picker.request_start()
    _wait(lambda: started, 15, "il job non è mai partito")

    window.close()

    assert not window._bridge.running  # nessun worker orfano dopo la chiusura
    assert not Path(started[0]).exists()  # §8.3: chiudere a metà è annullare
    assert not slot_errors


GESTURES = ("drop", "drop", "return", "return", "escape", "back", "wait", "wait")


@pytest.mark.fuzz
@pytest.mark.parametrize("seed", range(5))
def test_random_gestures_never_break_the_app(qapp, tmp_path: Path, mix_44k: Path,
                                             fake_worker, slot_errors, seed,
                                             monkeypatch: pytest.MonkeyPatch):
    from stemforge.ui.drop_zone import DropZone

    # Invio sul pulsante "Scegli un file" aprirebbe un dialogo modale vero
    monkeypatch.setattr(DropZone, "choose_files", lambda self: None)
    rng = random.Random(seed)
    second = Path(shutil.copy(mix_44k, tmp_path / "secondo.wav"))
    window = make_window(qapp, tmp_path)
    out = tmp_path / "out"
    done: list[str] = []
    window._bridge.done.connect(lambda out_dir, _m: done.append(out_dir))
    gestures = []
    for _ in range(30):
        gesture = rng.choice(GESTURES)
        gestures.append(gesture)
        if gesture == "drop":  # anche durante un job: entra in coda (§10.1)
            window.open_files([rng.choice([mix_44k, second])])
        elif gesture == "return":
            window._on_return()
        elif gesture == "escape":
            window._on_escape()
        elif gesture == "back":
            window._show_drop()
        QTest.qWait(rng.choice([0, 20, 150, 600]))
        assert not slot_errors, f"seme {seed}, dopo {gestures}: {slot_errors}"
    if rng.random() < 0.5:
        window.close()  # metà delle volte si chiude con un job forse in corso
    _wait(lambda: not window._bridge.running and window._probing is None, 60,
          f"seme {seed}: l'app non torna mai ferma dopo {gestures}")
    window.close()

    assert not slot_errors, f"seme {seed}: {slot_errors}"
    assert not _partials(out), f"seme {seed}: parziali {_partials(out)} dopo {gestures}"
    assert all((Path(d) / "manifest.json").exists() for d in done)
