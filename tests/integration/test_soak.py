"""T8 soak: un brano da 29 minuti e un batch di 20 brani dalla finestra vera, col worker finto in un
QProcess vero. Alla fine: tutti finiti, nessun figlio vivo, nessuna cartella
a metà, e memoria e handle del processo dell'interfaccia che non crescono.

shortcut: le misure (memoria privata, handle, PID vivi) sono solo Windows via
ctypes, niente psutil; su macOS/Linux il test resta da scrivere sulla macchina vera.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import re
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


LONG_SONG_S = 29 * 60
LONG_STEMS = ("vocals", "drums", "bass", "other")


def _write_long_song(path: Path, seconds: int, rate: int = 44100) -> None:
    """A pezzi da 60 s: il brano intero non passa mai dalla memoria del test."""
    import numpy as np
    import soundfile as sf

    rng = np.random.default_rng(7)
    with sf.SoundFile(str(path), "w", samplerate=rate, channels=2, subtype="PCM_16") as out:
        for start in range(0, seconds, 60):
            t = np.arange(start * rate, min(start + 60, seconds) * rate) / rate
            mono = 0.3 * np.sin(2 * np.pi * 220 * t) + 0.05 * rng.standard_normal(t.size)
            out.write(np.stack([mono, 0.8 * mono], axis=1))


def test_a_29_minute_song_goes_through_in_blocks(tmp_path: Path):
    """T8b2: oltre i 15 minuti il worker lavora a blocchi; gli stem devono
    sommarsi al mix lungo tutto il brano, giunture comprese."""
    import subprocess

    import numpy as np
    import soundfile as sf

    from stemforge.model.job import SeparationJob
    from stemforge.model.stem import StemKind
    from stemforge.worker import protocol

    song = tmp_path / "lungo.wav"
    _write_long_song(song, LONG_SONG_S)
    job = SeparationJob(source=song, wanted=tuple(StemKind(s) for s in LONG_STEMS),
                        quality="fast", out_dir=tmp_path / "out")
    started = time.monotonic()
    proc = subprocess.Popen([sys.executable, str(CHILD), "--peak"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8")
    out, err = proc.communicate(job.to_json() + "\n", timeout=900)
    peak_mb = float(re.search(r"peak_mb=(\d+)", err).group(1))
    messages = [m for m in map(protocol.decode, out.splitlines()) if m is not None]
    assert proc.returncode == 0, messages[-1:]
    done = messages[-1]
    assert isinstance(done, protocol.Done)
    print(f"\n29 min: {time.monotonic() - started:.0f} s, picco memoria del worker {peak_mb:.0f} MB")

    stems = {name: sf.SoundFile(str(Path(done.out_dir) / f"{name}.wav")) for name in LONG_STEMS}
    try:
        with sf.SoundFile(str(song)) as mix:
            assert all(s.frames == mix.frames for s in stems.values())
            for block in mix.blocks(blocksize=60 * 44100, dtype="float32"):
                total = sum(s.read(len(block), dtype="float32") for s in stems.values())
                assert np.abs(total - block).max() < 1e-4  # stem a 24 bit, mix a 16
    finally:
        for s in stems.values():
            s.close()
    # memoria privata: 3,9 GB con gli stem ricomposti in RAM, 1,8 GB con gli
    # accumulatori su file mappato (N5, 2026-12-02): oltre 2,5 GB sono tornati in RAM.
    # Servono ~5 GB liberi nella cartella temporanea, se no restano in RAM apposta
    assert peak_mb < 2560, f"worker a {peak_mb:.0f} MB su un brano da 29 minuti"
