"""T8 soak: un batch di 20 brani dalla finestra vera, col worker finto in un
QProcess vero. Alla fine: tutti finiti, nessun figlio vivo, nessuna cartella
a metà, e memoria e handle del processo dell'interfaccia che non crescono.

shortcut: le misure (memoria privata, handle, PID vivi) sono solo Windows via
ctypes, niente psutil; su macOS/Linux il test resta da scrivere sulla macchina vera.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import sys
import time
from ctypes import wintypes
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytestmark = [pytest.mark.soak,
              pytest.mark.skipif(sys.platform != "win32", reason="misure via Win32")]

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QTest  # noqa: E402
from test_ui_support import make_window, qapp, wait_for_probe  # noqa: E402,F401

CHILD = Path(__file__).parent / "ui_job_child.py"
SONGS = 20
STILL_ACTIVE = 259
_SELF = ctypes.c_void_p(-1)  # pseudo-handle del processo: a 64 bit va passato intero


class _Counters(ctypes.Structure):  # PROCESS_MEMORY_COUNTERS_EX
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
            "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
            "PagefileUsage", "PeakPagefileUsage", "PrivateUsage")]


def _private_mb() -> float:
    counters = _Counters()
    counters.cb = ctypes.sizeof(counters)
    assert ctypes.windll.kernel32.K32GetProcessMemoryInfo(_SELF, ctypes.byref(counters), counters.cb)
    return counters.PrivateUsage / 2**20


def _handles() -> int:
    count = wintypes.DWORD()
    assert ctypes.windll.kernel32.GetProcessHandleCount(_SELF, ctypes.byref(count))
    return count.value


def _alive(pid: int) -> bool:
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        kernel32.GetExitCodeProcess(wintypes.HANDLE(handle), ctypes.byref(code))
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(wintypes.HANDLE(handle))


def test_batch_of_twenty_songs_leaks_nothing(qapp, tmp_path: Path, mix_44k: Path,
                                             monkeypatch: pytest.MonkeyPatch):
    from stemforge.ui import bridge

    monkeypatch.setattr(bridge, "worker_command", lambda: [sys.executable, str(CHILD)])
    songs = [mix_44k] + [Path(shutil.copy(mix_44k, tmp_path / f"brano{i:02}.wav"))
                         for i in range(2, SONGS + 1)]
    window = make_window(qapp, tmp_path)
    done: list[str] = []
    failed: list[str] = []
    pids: list[int] = []
    samples: dict[int, tuple[float, int]] = {}

    def on_started(_out_dir: str) -> None:
        pids.append(window._bridge._process.processId())

    def on_done(out_dir: str, _manifest: str) -> None:
        done.append(out_dir)
        samples[len(done)] = (_private_mb(), _handles())

    window._bridge.started.connect(on_started)
    window._bridge.done.connect(on_done)
    window._bridge.failed.connect(lambda message, detail: failed.append(detail))
    window._on_files(songs)
    wait_for_probe(window)
    window._picker.request_start()
    deadline = time.monotonic() + 30 * SONGS
    while len(done) + len(failed) < SONGS or window._bridge.running:
        assert time.monotonic() < deadline, f"batch fermo: {len(done)} finiti, {failed}"
        QTest.qWait(20)
    window.close()

    assert not failed
    assert len({Path(d).name for d in done}) == SONGS
    assert all((Path(d) / "manifest.json").exists() for d in done)
    assert len(pids) == SONGS and not [pid for pid in pids if _alive(pid)], "worker orfani"
    # dal 3° al 20° brano: a regime non deve crescere niente di proporzionale ai job
    (mem_start, handles_start), (mem_end, handles_end) = samples[3], samples[SONGS]
    print(f"\nmemoria privata {mem_start:.0f} -> {mem_end:.0f} MB, "
          f"handle {handles_start} -> {handles_end}")
    assert mem_end - mem_start < 60, "memoria dell'interfaccia in crescita a ogni brano"
    assert handles_end - handles_start < 40, "handle in crescita a ogni brano"
