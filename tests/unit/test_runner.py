"""Il confine del processo worker (runner.main) eseguito in-process: nei test
d'integrazione gira solo nei figli, dove la copertura non arriva (C1)."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

from stemforge.engine import calibrate, demucs4
from stemforge.engine.contract import CancelledError
from stemforge.model.job import SeparationJob
from stemforge.model.stem import StemKind
from stemforge.worker import planning, protocol, runner


@pytest.fixture()
def child(monkeypatch: pytest.MonkeyPatch, capsys):
    """runner.main con argv e stdin dati; restituisce (codice, messaggi)."""
    monkeypatch.setattr(runner, "prepare_runtime_env", lambda: None)  # niente env globale

    def run(argv: list[str], stdin: str = "") -> tuple[int, list[protocol.Message]]:
        monkeypatch.setattr(sys, "argv", ["worker", *argv])
        monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
        code = runner.main()
        lines = capsys.readouterr().out.splitlines()
        return code, [m for m in map(protocol.decode, lines) if m is not None]

    return run


def _job_line(tmp_path: Path) -> str:
    return SeparationJob(source=tmp_path / "a.wav", wanted=(StemKind.VOCALS,),
                         quality="fast", out_dir=tmp_path / "out").to_json() + "\n"


@pytest.mark.parametrize("line", ["", "non è json\n", '{"source": "a.wav"}\n', "[]\n"])
def test_a_broken_request_is_refused_with_code_2(child, line):
    code, messages = child([], line)
    assert code == 2
    assert [type(m) for m in messages] == [protocol.Error]


@pytest.mark.parametrize(("raised", "expected_code", "expected"), [
    (None, 0, []),
    (CancelledError(), 130, []),  # annullato: il padre lo sa già, nessun messaggio
    (RuntimeError("boom"), 1, [protocol.Error]),
])
def test_job_outcome_becomes_exit_code(child, tmp_path, monkeypatch, raised, expected_code,
                                       expected):
    def fake_run_job(job, emit):
        assert job.quality == "fast"
        if raised is not None:
            raise raised

    monkeypatch.setattr(runner, "run_job", fake_run_job)
    code, messages = child([], _job_line(tmp_path))
    assert code == expected_code
    assert [type(m) for m in messages] == expected
    if expected:
        assert "boom" in messages[0].detail and "Traceback" not in messages[0].message


@pytest.fixture()
def prepare_env(tmp_path, monkeypatch):
    marker = tmp_path / "state" / "prepared.json"
    downloaded: list[str] = []
    monkeypatch.setattr(planning, "prepared_marker", lambda: marker)
    monkeypatch.setattr(demucs4, "ensure_models", downloaded.append)
    monkeypatch.setattr(calibrate, "resolve_job_device", lambda requested: "cpu")
    monkeypatch.setattr(calibrate, "first_run_calibration", lambda device: {})
    return marker, downloaded


def test_prepare_downloads_calibrates_and_marks(child, prepare_env):
    marker, downloaded = prepare_env
    code, messages = child(["--prepare"])
    assert code == 0
    assert downloaded == list(runner._PREPARE_MODELS)
    phases = [m for m in messages if isinstance(m, protocol.Phase)]
    assert [(p.pass_index, p.pass_count) for p in phases] == [(1, 3), (2, 3), (3, 3)]
    assert isinstance(messages[-1], protocol.Done)
    assert json.loads(marker.read_text(encoding="utf-8")) == {"models": list(runner._PREPARE_MODELS)}


def test_failed_prepare_says_why_and_leaves_no_marker(child, prepare_env, monkeypatch):
    marker, _ = prepare_env

    def offline(name: str) -> None:
        raise OSError("rete assente")

    monkeypatch.setattr(demucs4, "ensure_models", offline)
    code, messages = child(["--prepare"])
    assert code == 1
    assert isinstance(messages[-1], protocol.Error) and "rete assente" in messages[-1].detail
    assert not marker.exists()  # il primo avvio riparte al prossimo avvio (§9.4)
