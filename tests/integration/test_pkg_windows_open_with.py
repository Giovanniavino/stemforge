"""Il collaudo di "Apri con" distingue l'app avviata da un avvio fallito (§9.7).

Un exe PyInstaller che fallisce all'avvio resta vivo con una MessageBox
d'errore: "processo vivo dopo 10 s" passerebbe lo stesso.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="finestre Win32: solo Windows")

ROOT = Path(__file__).resolve().parents[2]
_WAIT_S = 20
# come il bootloader di PyInstaller quando lo script muore all'avvio
_ERROR_BOX = "import ctypes; ctypes.windll.user32.MessageBoxW(None, 'Unhandled exception', 'StemForge', 0x10)"


@pytest.fixture()
def wi(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(ROOT / "packaging" / "windows"))
    import windows_integration

    return windows_integration


def test_open_with_launches_with_real_windows(wi, monkeypatch, tmp_path):
    # la CI imposta QT_QPA_PLATFORM=offscreen: con quello Qt non crea finestre Win32 (Release #8)
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = tmp_path / "app"
    monkeypatch.setattr(wi, "_value", lambda *args: f'"{app}\\StemForge.exe" "%1"')
    monkeypatch.setattr(wi, "data_dir", lambda: tmp_path / "dati")
    monkeypatch.setattr(wi, "_check_main_window", lambda pid: None)
    monkeypatch.setattr(wi.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(wi.subprocess, "run", lambda *args, **kwargs: None)
    seen: dict = {}

    class Alive:
        pid, returncode = 1, None

        def poll(self):
            return None

        def wait(self, timeout=None):
            return 0

    def popen(command, **kwargs):
        seen.update(kwargs)
        return Alive()

    monkeypatch.setattr(wi.subprocess, "Popen", popen)
    with pytest.raises(AssertionError, match="log non scritto"):
        wi.check_open_with_launch(app, 0)
    assert "QT_QPA_PLATFORM" not in seen["env"] and "PATH" in {k.upper() for k in seen["env"]}


def test_models_are_measured_right_before_uninstall(wi, monkeypatch, tmp_path):
    # aperta con "Apri con", l'app inizia a scaricare un modello: non e' colpa
    # del disinstallatore (Release #9)
    monkeypatch.syspath_prepend(str(ROOT / "packaging" / "ci"))
    import verify_windows_installer as verifier

    models = {"footprint": (4, 100)}

    def open_with(app_dir, alive_s):
        models["footprint"] = (5, 150)
        return "aperta"

    monkeypatch.setattr(wi, "default_associations", lambda: {})
    monkeypatch.setattr(wi, "models_footprint", lambda: models["footprint"])
    monkeypatch.setattr(wi, "check_open_with_launch", open_with)
    monkeypatch.setattr(wi, "check_integration_removed", lambda: "pulito")
    monkeypatch.setattr(wi, "tree_size", lambda path: 0)
    monkeypatch.setattr(wi, "longest_path", lambda path: 0)
    monkeypatch.setattr(verifier, "_install", lambda *args: tmp_path / "disinstallata")
    monkeypatch.setattr(verifier, "_check_installed", lambda *args: [])
    monkeypatch.setattr(verifier, "_uninstall", lambda: None)
    args = verifier.argparse.Namespace(skip_selftest=True, skip_open_with=False)
    result = verifier._run_case(tmp_path / "setup.exe", ("predefinita", None, False), tmp_path / "r.json", args)
    assert result["ok"] and "aperta" in result["checks"]


def test_install_folders_use_long_names(wi, monkeypatch, tmp_path):
    # sul runner TEMP e' C:\Users\RUNNER~1: i collegamenti puntano al nome lungo (Release #10)
    import ctypes

    monkeypatch.syspath_prepend(str(ROOT / "packaging" / "ci"))
    import verify_windows_installer as verifier

    scratch = tmp_path / "cartella-dal-nome-lungo"
    scratch.mkdir()
    buf = ctypes.create_unicode_buffer(1024)
    ctypes.windll.kernel32.GetShortPathNameW(str(scratch), buf, 1024)
    if "~" not in buf.value:
        pytest.skip("nomi corti 8.3 spenti su questo disco")
    targets = []
    monkeypatch.setattr(verifier.tempfile, "mkdtemp", lambda prefix: buf.value)
    monkeypatch.setattr(verifier.shutil, "rmtree", lambda path: None)
    monkeypatch.setattr(wi, "installed_dir", lambda: None)
    monkeypatch.setattr(wi, "virtualized_localappdata", lambda: None)
    monkeypatch.setattr(verifier, "_run_case", lambda s, case, r, a: targets.append(case[1]) or {"ok": True})
    monkeypatch.setattr(verifier, "_long_cases", lambda *args: [])
    setup = tmp_path / "setup.exe"
    setup.write_bytes(b"x")
    monkeypatch.setattr(sys, "argv", ["v", str(setup), str(tmp_path / "r.json"), "--matrix"])
    assert verifier.main() == 0
    assert targets[1].is_relative_to(scratch) and "~" not in str(targets[1])


def test_error_dialog_is_not_the_main_window(wi):
    # il python.exe di un venv è un lanciatore: la finestra sarebbe del processo figlio
    proc = subprocess.Popen([sys._base_executable, "-I", "-c", _ERROR_BOX])
    try:
        deadline = time.monotonic() + _WAIT_S
        while not wi.process_windows(proc.pid) and time.monotonic() < deadline:
            time.sleep(0.2)
        assert ("#32770", "StemForge") in wi.process_windows(proc.pid)
        with pytest.raises(AssertionError, match="nessuna finestra principale"):
            wi._check_main_window(proc.pid)
    finally:
        proc.kill()
        proc.wait(timeout=30)
