"""La pipeline divide in blocchi secondo la RAM che trova (BUILD_SPEC §6.1 punto 3).

RAM finta iniettata in run_job: con poca memoria un brano di 45 s va a
blocchi, con l'invariante e la lunghezza in campioni intatte.
"""

from __future__ import annotations

import numpy as np
import soundfile as sf

from stemforge.engine import blocks
from stemforge.model.job import SeparationJob
from stemforge.model.stem import StemKind as K
from stemforge.worker.pipeline import run_job

from tests.conftest import write_fixture
from tests.integration.conftest import FakeDemucs
from tests.integration.test_pipeline_fake import RECONSTRUCTION_LIMIT_DBFS, reconstruction_rms_dbfs

SR = 44100
SONG_S = 45.0
# Una RAM in cui una passata regge solo 20 s di audio, stem a lunghezza
# piena compresi: si ricava dalle costanti misurate invece di fissare un
# numero che smetterebbe di dividere al prossimo aggiornamento delle misure.
_FITS_S = 20.0
LOW_RAM = int(
    (blocks.PASS_FIXED_BYTES + _FITS_S * blocks.PASS_BYTES_PER_AUDIO_S) / blocks.RAM_FRACTION
    + blocks.output_bytes(3, 2, int(SONG_S * SR))
)


class RecordingDemucs(FakeDemucs):
    def __init__(self) -> None:
        super().__init__()
        self.chunk_frames: list[int] = []

    def separate(self, audio, wanted, on_progress, should_cancel):
        self.chunk_frames.append(int(audio.shape[-1]))
        return super().separate(audio, wanted, on_progress, should_cancel)


def _run(tmp_path, source, available, out_name):
    fake = RecordingDemucs()
    cache = {("demucs4", "htdemucs_ft", "cpu", "balanced"): fake}
    readings: list[int | None] = []

    def probe():
        readings.append(available)
        return available

    job = SeparationJob(source=source, wanted=(K.VOCALS, K.DRUMS, K.OTHER), quality="balanced",
                        out_dir=tmp_path / out_name, device="cpu")
    result = run_job(job, lambda m: None, backends=cache, available_memory=probe)
    return result, fake, readings


def test_low_ram_splits_the_pass_and_keeps_the_invariant(tmp_path):
    source = write_fixture(tmp_path / "lungo.wav", SR, seconds=SONG_S)
    result, fake, readings = _run(tmp_path, source, LOW_RAM, "poca")

    usable = blocks.memory_for_blocks(LOW_RAM, blocks.output_bytes(3, 2, int(SONG_S * SR)))
    limit = int(blocks.block_length_s(usable) * SR)
    assert readings == [LOW_RAM], "la RAM si legge una volta per passata, a modello caricato"
    assert len(fake.chunk_frames) > 1, "con poca RAM 45 s non vanno in una passata sola"
    assert max(fake.chunk_frames) <= limit
    assert reconstruction_rms_dbfs(result.out_dir, source) < RECONSTRUCTION_LIMIT_DBFS
    mix, _ = sf.read(source, always_2d=True)
    for stem in result.out_dir.glob("*.wav"):
        assert sf.info(str(stem)).frames == mix.shape[0], f"{stem.name}: lunghezza diversa"


def test_blocks_give_the_same_stems_as_one_pass(tmp_path):
    source = write_fixture(tmp_path / "lungo.wav", SR, seconds=SONG_S)
    split, fake_split, _ = _run(tmp_path, source, LOW_RAM, "blocchi")
    whole, fake_whole, _ = _run(tmp_path, source, 64 * 10**9, "intero")
    assert len(fake_whole.chunk_frames) == 1 < len(fake_split.chunk_frames)
    for stem in ("vocals.wav", "drums.wav", "other.wav"):
        a, _ = sf.read(split.out_dir / stem, dtype="float32")
        b, _ = sf.read(whole.out_dir / stem, dtype="float32")
        # 24 bit: un passo di quantizzazione è 1.2e-7
        assert np.max(np.abs(a - b)) < 1e-6, stem


class _EchoBackend:
    """Restituisce il blocco ricevuto per ogni sorgente: basta a contare i blocchi."""

    samplerate = SR

    def __init__(self) -> None:
        self.chunk_frames: list[int] = []

    def separate(self, audio, wanted, on_progress, should_cancel):
        self.chunk_frames.append(int(audio.shape[-1]))
        return {kind: audio.clone() for kind in wanted}


def test_full_length_stems_are_reserved_before_sizing_the_blocks():
    # Gli stem a lunghezza piena restano in RAM qualunque sia il blocco:
    # una RAM che basterebbe al brano intero SENZA contarli deve dividere.
    from stemforge.worker.passes import run_pass_blocks

    seconds = 60.0
    frames = int(seconds * SR)
    wanted = frozenset({K.VOCALS, K.DRUMS, K.BASS, K.OTHER})
    pass_only = blocks.PASS_FIXED_BYTES + seconds * blocks.PASS_BYTES_PER_AUDIO_S
    available = int(pass_only / blocks.RAM_FRACTION) + 1_000_000
    assert len(blocks.split_blocks(frames, SR, available)) == 1, "premessa del test"

    backend = _EchoBackend()
    work = np.zeros((2, frames), dtype=np.float32)
    out = run_pass_blocks(backend, work, wanted, lambda v: None, lambda: False, lambda: available)
    assert len(backend.chunk_frames) > 1
    assert all(o.shape == (2, frames) for o in out.values())


def test_memory_for_blocks_never_goes_negative():
    assert blocks.memory_for_blocks(None, 10**9) is None
    assert blocks.memory_for_blocks(10**9, 2 * 10**9) == 0
    assert blocks.memory_for_blocks(3 * 10**9, 10**9) == 2 * 10**9


def test_writing_a_stem_does_not_copy_it(tmp_path):
    """T8b2: su 29 minuti ogni copia intera di uno stem vale ~0,6 GB. Prima la
    scrittura ne faceva tre (trasposta contigua, |x|, x² in float64)."""
    import tracemalloc

    from stemforge.export import folder

    stem = np.random.default_rng(3).uniform(-0.5, 0.5, (2, 180 * SR)).astype(np.float32)
    tracemalloc.start()
    try:
        written = folder.write_stem(tmp_path, K.VOCALS, stem, SR, "wav")
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < stem.nbytes / 4, f"{peak / 2**20:.0f} MB per uno stem da {stem.nbytes / 2**20:.0f}"
    back, _ = sf.read(str(written.path), dtype="float32", always_2d=True)
    assert np.abs(back.T - stem).max() < 1e-6  # 24 bit
    assert written.peak_dbfs == folder.dbfs(float(np.abs(stem).max()))
    assert abs(written.rms_dbfs - folder.dbfs(float(np.sqrt(np.mean(stem.astype(np.float64) ** 2))))) < 1e-9


def test_progress_across_blocks_climbs_to_one():
    # T3c: a blocchi l'avanzamento di ogni blocco è una fetta della passata
    from stemforge.worker.passes import run_pass_blocks

    class HalfwayEcho(_EchoBackend):
        def separate(self, audio, wanted, on_progress, should_cancel):
            on_progress(0.5)
            on_progress(1.0)
            return super().separate(audio, wanted, on_progress, should_cancel)

    frames = int(60.0 * SR)
    available = int((blocks.PASS_FIXED_BYTES + 30.0 * blocks.PASS_BYTES_PER_AUDIO_S) / blocks.RAM_FRACTION)
    backend, seen = HalfwayEcho(), []
    run_pass_blocks(backend, np.zeros((2, frames), dtype=np.float32), frozenset({K.VOCALS}),
                    seen.append, lambda: False, lambda: available)
    n = len(backend.chunk_frames)
    assert n > 1, "premessa: a blocchi"
    assert seen == [(i + v) / n for i in range(n) for v in (0.5, 1.0)]


def test_block_stems_go_to_disk_only_if_the_temp_volume_has_room(monkeypatch):
    # N5: un file mappato su un disco pieno non dà un errore ma un crash
    # (SIGBUS su macOS/Linux): senza posto, gli stem restano in RAM come prima
    from stemforge.worker import passes

    frames = int(60.0 * SR)
    wanted = frozenset({K.VOCALS, K.DRUMS})
    available = int((blocks.PASS_FIXED_BYTES + 30.0 * blocks.PASS_BYTES_PER_AUDIO_S) / blocks.RAM_FRACTION)
    work = np.zeros((2, frames), dtype=np.float32)
    needed = len(wanted) * work.nbytes
    # due volte gli accumulatori: dopo ci vanno anche gli stem scritti
    for free, on_disk in ((2 * needed, False), (2 * needed + 1, True)):
        monkeypatch.setattr(passes, "_temp_free_bytes", lambda: free)
        backend = _EchoBackend()
        out = passes.run_pass_blocks(backend, work, wanted, lambda v: None, lambda: False, lambda: available)
        assert len(backend.chunk_frames) > 1, "premessa: a blocchi"
        assert {isinstance(o, np.memmap) for o in out.values()} == {on_disk}, free
