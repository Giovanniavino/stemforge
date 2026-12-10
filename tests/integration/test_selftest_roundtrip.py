"""Il giro di prova del selftest (worker vero lanciato come lo lancia l'app)
col worker finto al posto di Demucs: senza rete e senza pesi (C1)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from stemforge.worker import selftest

CHILD = Path(__file__).parent / "ui_job_child.py"
DIES = "import sys; sys.stdin.readline(); sys.exit(3)"
FAILS = ("import sys; sys.stdin.readline(); from stemforge.worker import protocol; "
         "protocol.write_message(sys.stdout, protocol.Error(message='niente', detail='tb'))")


def test_roundtrip_with_the_fake_worker_checks_the_stems(tmp_path, monkeypatch):
    monkeypatch.setattr(selftest, "worker_command", lambda: [sys.executable, str(CHILD)])
    result = selftest._check_worker_roundtrip(tmp_path, network=True)
    assert "residuo" in result


@pytest.mark.parametrize(("code", "expected"), [(DIES, "senza risultato"), (FAILS, "niente")])
def test_roundtrip_reports_a_broken_worker(tmp_path, monkeypatch, code, expected):
    monkeypatch.setattr(selftest, "worker_command", lambda: [sys.executable, "-c", code])
    with pytest.raises(RuntimeError, match=expected):
        selftest._check_worker_roundtrip(tmp_path, network=True)


def test_stems_that_do_not_add_up_are_caught(tmp_path, monkeypatch):
    monkeypatch.setattr(selftest, "worker_command", lambda: [sys.executable, str(CHILD)])
    selftest._check_worker_roundtrip(tmp_path, network=True)
    out = next(p for p in (tmp_path / "out").iterdir() if p.is_dir())
    import soundfile as sf

    data, rate = sf.read(str(out / "other.wav"), always_2d=True)
    sf.write(str(out / "other.wav"), data * 0.5, rate, subtype="PCM_24")
    with pytest.raises(AssertionError, match="lontana dal mix"):
        selftest._verify_stems(out, tmp_path / "selftest.wav")
