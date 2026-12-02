"""Figlio per test_machines_windows.py: una macchina più piccola dentro questa.

`mem <byte>`: si chiude in un Job Object con quel limite di memoria e
stampa la RAM che il motore crede di avere. Non alloca nulla di grosso.
`cpu <maschera> <wav> <cartella>`: si lega a quei core, esegue un job
col FakeDemucs e stampa i thread che torch usa.
Una riga JSON su stdout.
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
from ctypes import wintypes
from pathlib import Path

# il conftest del pacchetto test non è importabile da uno script figlio
sys.path.insert(0, str(Path(__file__).parent))

_JOB_LIMITS = 9  # JobObjectExtendedLimitInformation
_LIMIT_PROCESS_MEMORY = 0x100
_LIMIT_JOB_MEMORY = 0x200


class _Basic(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _Extended(ctypes.Structure):
    _fields_ = [
        ("Basic", _Basic),
        ("IoInfo", ctypes.c_ulonglong * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def _kernel32() -> ctypes.WinDLL:
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.GetCurrentProcess.restype = wintypes.HANDLE
    return k


def _check(ok: int, what: str) -> None:
    if not ok:
        raise OSError(ctypes.get_last_error(), what)


def limited_memory(limit: int) -> dict:
    k = _kernel32()
    job = k.CreateJobObjectW(None, None)
    _check(job, "CreateJobObjectW")
    info = _Extended()
    info.Basic.LimitFlags = _LIMIT_PROCESS_MEMORY | _LIMIT_JOB_MEMORY
    info.ProcessMemoryLimit = info.JobMemoryLimit = limit
    _check(k.SetInformationJobObject(job, _JOB_LIMITS, ctypes.byref(info), ctypes.sizeof(info)),
           "SetInformationJobObject")
    # assegnarsi da sé equivale a nascere nel job: la lettura della RAM è per processo
    _check(k.AssignProcessToJobObject(job, wintypes.HANDLE(k.GetCurrentProcess())),
           "AssignProcessToJobObject")
    from stemforge.engine import device

    return {"engine": device.available_memory_bytes()}


def pinned_job(mask: int, source: Path, out_dir: Path) -> dict:
    k = _kernel32()
    # prima di importare torch: il suo pool di thread si dimensiona all'import
    _check(k.SetProcessAffinityMask(wintypes.HANDLE(k.GetCurrentProcess()), ctypes.c_size_t(mask)),
           "SetProcessAffinityMask")
    import torch
    from conftest import FakeDemucs

    from stemforge.model.job import SeparationJob
    from stemforge.model.stem import StemKind as K
    from stemforge.worker.pipeline import run_job

    cache = {("demucs4", "htdemucs_ft", "cpu", "balanced"): FakeDemucs()}
    job = SeparationJob(source=source, wanted=(K.VOCALS, K.DRUMS), quality="balanced",
                        out_dir=out_dir, device="cpu")
    result = run_job(job, lambda m: None, backends=cache)
    return {"torch_threads": torch.get_num_threads(), "cpu_count": os.cpu_count(),
            "stems": sorted(p.name for p in result.out_dir.glob("*.wav"))}


def main() -> int:
    mode = sys.argv[1]
    if mode == "mem":
        report = limited_memory(int(sys.argv[2]))
    else:
        report = pinned_job(int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
