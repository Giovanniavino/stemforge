"""Le passate di un job: 1° stadio con ripiego su CPU, 2° stadio, blocchi.

BUILD_SPEC §5.1.1, §5.2.4, §5.7 regola 6, §6.1, D8. Staccato da
pipeline.py, che resta l'orchestrazione: qui c'è come si esegue UNA
passata.

- Ogni passata va a blocchi (engine/blocks.py), con la lunghezza che
  la RAM disponibile IN QUEL MOMENTO consente: il modello è già
  caricato e gli array del brano già allocati, quindi la lettura è
  quella che conta.
- Un acceleratore (MPS, CUDA) che fallisce durante un job: la passata,
  di 1° o di 2° stadio, si rifà sulla CPU con un avviso (D8). Un errore di calcolo spegne
  l'acceleratore per i job successivi; una memoria esaurita no, è
  contingente.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from stemforge.engine import blocks, device
from stemforge.engine.contract import Backend, BackendUnavailable, CancelledError, effective_quality
from stemforge.engine.errors import is_memory_error
from stemforge.engine.planner import Pass
from stemforge.engine.registry import create_backend
from stemforge.model.stem import StemKind
from stemforge.worker.i18n import t

log = logging.getLogger(__name__)

BackendCache = dict[tuple[str, str, str, str], Backend]
MemoryProbe = Callable[[], "int | None"]


@dataclass
class JobState:
    device: str
    available_memory: MemoryProbe = device.available_memory_bytes
    stage1: dict[StemKind, np.ndarray] = field(default_factory=dict)
    stems: dict[StemKind, np.ndarray] = field(default_factory=dict)
    wet_vocals: dict[str, np.ndarray] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    unavailable: list[Pass] = field(default_factory=list)


def get_backend(
    cache: BackendCache, name: str, model: str, device_name: str, quality_name: str
) -> Backend:
    key = (name, model, device_name, quality_name)
    if key not in cache:
        quality = effective_quality(quality_name, device_name)
        cache[key] = create_backend(name, model, device_name, quality)
    return cache[key]


def _accumulator(shape: tuple[int, int], on_disk: bool) -> np.ndarray:
    """Dove si ricompone uno stem. A blocchi (brani lunghi o poca RAM) sta in
    un file temporaneo mappato: le pagine le scarica il sistema sul file,
    non in swap, e il file sparisce quando l'array non serve più (N5)."""
    if not on_disk:
        return np.zeros(shape, dtype=np.float32)
    # shortcut: lo spazio si controlla alla creazione (run_pass_blocks); se un
    # altro programma riempie il disco durante il job, macOS/Linux danno SIGBUS.
    # Da chiudere con una preallocazione (posix_fallocate) se capita
    return np.memmap(tempfile.TemporaryFile(prefix="stemforge-"), dtype=np.float32, mode="w+", shape=shape)


def _temp_free_bytes() -> int:
    return shutil.disk_usage(tempfile.gettempdir()).free


def run_pass_blocks(
    backend: Backend,
    work: np.ndarray,
    wanted: frozenset[StemKind],
    on_progress: Callable[[float], None],
    should_cancel: Callable[[], bool],
    available_memory: MemoryProbe,
) -> dict[StemKind, np.ndarray]:
    """Esegue una passata a blocchi e ricompone con overlap-add complementare."""
    import torch

    total = work.shape[-1]
    budget = blocks.memory_for_blocks(
        available_memory(), blocks.output_bytes(len(wanted), work.shape[0], total)
    )
    parts = blocks.split_blocks(total, backend.samplerate, budget)
    # a blocchi gli stem si ricompongono su file, se il volume temporaneo li
    # contiene due volte: dopo vanno scritti gli stem a 24 bit (3/4 di loro),
    # e di solito il volume è lo stesso. Altrimenti in RAM come prima (N5)
    on_disk = len(parts) > 1 and _temp_free_bytes() > 2 * len(wanted) * work.nbytes
    outputs: dict[StemKind, np.ndarray] = {}
    for index, block in enumerate(parts):
        chunk = torch.from_numpy(np.ascontiguousarray(work[:, block.start : block.end]))

        def block_progress(value: float, _i: int = index, _n: int = len(parts)) -> None:
            on_progress((_i + value) / _n)

        result = backend.separate(chunk, wanted, block_progress, should_cancel)
        for kind, tensor in result.items():
            if kind not in outputs:
                outputs[kind] = _accumulator((tensor.shape[0], total), on_disk=on_disk)
            blocks.overlap_add(outputs[kind], tensor.numpy(), block)
    return outputs


def _first_stage_wanted(p: Pass, backend: Backend) -> frozenset[StemKind]:
    if p.mode == "full":
        # Insieme completo (§5.1.1 in `best`): tutte le sorgenti del
        # modello, così ogni sotto-modello del bag viene eseguito.
        return frozenset(backend.provides)
    return frozenset(p.needed)


def _with_cpu_fallback(state: JobState, run_on: Callable[[str], None]) -> None:
    """Esegue una passata sul device del job; se un acceleratore fallisce
    la rifà sulla CPU con un avviso (D8), per OGNI passata e OGNI
    acceleratore. Un errore di calcolo boccia l'acceleratore per i job
    successivi, una memoria esaurita no: è contingente."""
    try:
        run_on(state.device)
    except (CancelledError, BackendUnavailable):
        raise
    except Exception as exc:
        if state.device not in device.ACCELERATORS:
            raise
        log.warning("%s fallito, ripiego su CPU", state.device, exc_info=True)
        if not is_memory_error(exc):
            device.save_verdict(state.device, False, f"errore durante un job: {exc!r}")
        state.warnings.append(t("warn.accel_fallback", device=state.device.upper()))
        state.device = "cpu"
        run_on("cpu")


def run_first_stage(
    quality: str,
    p: Pass,
    work: np.ndarray,
    backends: BackendCache,
    state: JobState,
    on_progress: Callable[[float], None],
    should_cancel: Callable[[], bool],
) -> None:
    """1° stadio, con ripiego su CPU se l'acceleratore fallisce (D8)."""

    def run_on(device_name: str) -> None:
        backend = get_backend(backends, p.backend, p.model, device_name, quality)
        wanted = _first_stage_wanted(p, backend)
        state.stage1 = run_pass_blocks(
            backend, work, wanted, on_progress, should_cancel, state.available_memory
        )

    _with_cpu_fallback(state, run_on)
    state.stems.update(state.stage1)


def _second_stage_result(
    p: Pass,
    source: np.ndarray,
    backends: BackendCache,
    quality: str,
    state: JobState,
    on_progress: Callable[[float], None],
    should_cancel: Callable[[], bool],
) -> dict[StemKind, np.ndarray] | None:
    """Uscita della passata, con lo stesso ripiego su CPU del 1° stadio
    (D8); None se il modello non c'è (§5.2.4: lo stem base sopravvive)."""
    result: dict[StemKind, np.ndarray] = {}

    def run_on(device_name: str) -> None:
        backend = get_backend(backends, p.backend, p.model, device_name, quality)
        result.update(run_pass_blocks(
            backend, source, frozenset(p.needed), on_progress, should_cancel,
            state.available_memory,
        ))

    try:
        _with_cpu_fallback(state, run_on)
    except BackendUnavailable:
        log.info("2° stadio %s non disponibile", p.backend, exc_info=True)
        state.warnings.append(t(f"warn.unavailable.{p.backend}"))
        state.unavailable.append(p)
        return None
    return result


def run_second_stage(
    p: Pass,
    backends: BackendCache,
    quality: str,
    state: JobState,
    on_progress: Callable[[float], None],
    should_cancel: Callable[[], bool],
) -> None:
    assert p.input_stem is not None
    source = state.stems.get(p.input_stem, state.stage1.get(p.input_stem))
    if source is None:
        state.warnings.append(t("warn.missing_input", label=t(f"phase.{p.backend}")))
        state.unavailable.append(p)
        return
    result = _second_stage_result(p, source, backends, quality, state, on_progress, should_cancel)
    if result is None:
        return
    if p.backend == "dereverb":
        state.wet_vocals["wet"] = source
        state.stems[StemKind.VOCALS] = result[StemKind.VOCALS]
        return
    if p.backend == "vocalsplit":
        lead = result[StemKind.LEAD_VOCALS]
        state.stems[StemKind.LEAD_VOCALS] = lead
        # backing per sottrazione: esatta, l'invariante regge (§5.2.2).
        state.stems[StemKind.BACKING_VOCALS] = source - lead
        return
    state.stems.update(result)
