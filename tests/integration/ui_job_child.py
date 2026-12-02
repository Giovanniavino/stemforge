"""Worker finto per i test di reattività: pipeline vera, backend finto.

Lanciato dal WorkerBridge al posto del worker (test_ui_responsiveness.py):
legge il job da stdin e parla il protocollo vero su stdout, come runner.py.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

# il conftest del pacchetto test non è importabile da uno script figlio
sys.path.insert(0, str(Path(__file__).parent))
from conftest import FakeDemucs  # noqa: E402

from stemforge.engine import calibrate  # noqa: E402
from stemforge.worker import assemble, runner  # noqa: E402
from stemforge.worker.pipeline import run_job  # noqa: E402

CHUNK_DELAY_S = 0.05  # ~1 s di job: abbastanza avanzamento da osservare
SLOW_WRITE_S = 2.0  # --slow-write: finestra per uccidere il figlio a metà scrittura


def _slowed(function):
    def wrapper(*args, **kwargs):
        time.sleep(SLOW_WRITE_S)
        return function(*args, **kwargs)
    return wrapper


def _gpu_breaks(audio, wanted, on_progress, should_cancel):
    on_progress(0.3)
    raise RuntimeError("CUDA error: an illegal memory access was encountered")


def _out_of_memory(audio, wanted, on_progress, should_cancel):
    on_progress(0.3)
    raise MemoryError("finta")


def _backends(quality: str) -> dict:
    fake = FakeDemucs(chunk_delay_s=CHUNK_DELAY_S)
    if "--oom" in sys.argv:  # test_chaos.py: memoria finita a metà passata
        fake.separate = _out_of_memory
    cache = {("demucs4", model, "cpu", quality): fake for model in ("htdemucs_ft", "htdemucs_6s")}
    if "--accel-fails" in sys.argv:  # test_chaos.py: la GPU dichiarata buona si rompe a metà
        gpu = FakeDemucs()
        gpu.separate = _gpu_breaks
        cache.update({("demucs4", model, "cuda", quality): gpu
                      for model in ("htdemucs_ft", "htdemucs_6s")})
        calibrate.resolve_job_device = lambda requested: "cuda"
    return cache


def main() -> int:
    if "--slow-write" in sys.argv:  # test_chaos.py: prima gli stem, poi il manifest
        assemble._write_files = _slowed(assemble._write_files)
        assemble.folder.write_manifest = _slowed(assemble.folder.write_manifest)
    # runner.main: lo stesso confine di processo del worker vero (Error, codici d'uscita)
    runner.run_job = lambda job, emit: run_job(job, emit, backends=_backends(job.quality))
    return runner.main()


if __name__ == "__main__":
    sys.exit(main())
