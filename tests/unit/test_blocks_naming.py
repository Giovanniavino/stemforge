"""Blocchi/overlap-add (§5.7 regola 6), lunghezze, naming cartelle (§7.3)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from stemforge.engine.audio_io import (
    BLOCK_THRESHOLD_S,
    match_length,
    overlap_add,
    split_blocks,
    to_original_channels,
)
from stemforge.export.folder import allocate_out_dir


def test_short_file_is_one_block():
    assert len(split_blocks(44100 * 60, 44100)) == 1


def test_long_file_splits_with_overlap():
    frames = int(44100 * (BLOCK_THRESHOLD_S + 600))  # 25 minuti
    blocks = split_blocks(frames, 44100)
    assert len(blocks) > 1
    assert blocks[0].fade_in == 0
    for prev, cur in zip(blocks, blocks[1:]):
        assert cur.fade_in > 0
        assert cur.start == prev.end - cur.fade_in  # si sovrappongono
    assert blocks[-1].end == frames


def test_overlap_add_reconstructs_identity():
    # rampe complementari: se i blocchi portano lo stesso segnale,
    # la ricomposizione è il segnale, esattamente (w + (1-w) = 1).
    # 1 kHz: stessi blocchi in secondi; a 44,1 kHz il test chiedeva ~1,4 GB
    # e cadeva (T8a) quando la macchina aveva poca memoria libera
    rate = 1000
    frames = int(rate * (BLOCK_THRESHOLD_S + 120))
    rng = np.random.default_rng(seed=1)
    signal = rng.standard_normal((2, frames)).astype(np.float32)
    blocks = split_blocks(frames, rate)
    assert len(blocks) > 1 and blocks[1].fade_in > 0  # le rampe ci sono davvero
    out = np.zeros_like(signal)
    for block in blocks:
        overlap_add(out, signal[:, block.start : block.end], block)
    np.testing.assert_allclose(out, signal, atol=1e-6)


def test_match_length_trims_and_pads():
    audio = np.ones((2, 100), dtype=np.float32)
    assert match_length(audio, 80).shape == (2, 80)
    padded = match_length(audio, 130)
    assert padded.shape == (2, 130)
    assert np.all(padded[:, 100:] == 0)
    assert match_length(audio, 100) is audio


def test_mono_roundtrip_is_exact():
    mono = np.random.default_rng(2).standard_normal((1, 500)).astype(np.float32)
    stereo = np.repeat(mono, 2, axis=0)
    back = to_original_channels(stereo, 1)
    np.testing.assert_array_equal(back, mono)


def test_out_dir_collision_gets_suffix(tmp_path: Path):
    first = allocate_out_dir(tmp_path, "Brano.mp3")
    second = allocate_out_dir(tmp_path, "Brano.mp3")
    third = allocate_out_dir(tmp_path, "Brano.mp3")
    assert first.name == "Brano"
    assert second.name == "Brano (2)"
    assert third.name == "Brano (3)"
    assert first.exists() and second.exists() and third.exists()


def test_out_dir_taken_between_check_and_create_gets_suffix(tmp_path: Path, monkeypatch):
    # due job insieme: la cartella nasce fra il controllo e la creazione (T4d)
    (tmp_path / "Brano").mkdir()
    monkeypatch.setattr(Path, "exists", lambda self: False)
    assert allocate_out_dir(tmp_path, "Brano.mp3").name == "Brano (2)"


def test_out_base_that_is_a_file_fails_instead_of_looping(tmp_path):
    # T9: su Windows mkdir(parents=True) dice FileExistsError anche quando il
    # genitore è un file, e il ciclo dei suffissi girava per sempre
    import threading

    not_a_folder = tmp_path / "out"
    not_a_folder.write_text("file", encoding="utf-8")
    outcome: list[BaseException | Path] = []

    def attempt() -> None:
        try:
            outcome.append(allocate_out_dir(not_a_folder, "Brano.mp3"))
        except OSError as exc:
            outcome.append(exc)

    worker = threading.Thread(target=attempt, daemon=True)
    worker.start()
    worker.join(timeout=5)
    assert outcome, "allocate_out_dir non torna"
    assert isinstance(outcome[0], OSError)


def test_overlap_add_ramps_from_old_to_new():
    """T3b: con lo stesso segnale nei due blocchi passa qualsiasi rampa; qui il
    vecchio vale 1 e il nuovo 0, quindi nella giuntura si legge proprio 1-w."""
    from stemforge.engine.blocks import Block

    fade = 4
    dest = np.ones((1, 10), dtype=np.float32)
    overlap_add(dest, np.zeros((1, 6), dtype=np.float32), Block(start=4, end=10, fade_in=fade))
    assert dest.dtype == np.float32
    np.testing.assert_array_equal(dest[0], [1, 1, 1, 1, 1.0, 0.75, 0.5, 0.25, 0, 0])


def test_block_edges():
    from stemforge.engine import blocks

    rate = 1000
    assert len(split_blocks(BLOCK_THRESHOLD_S * rate, rate)) == 1  # 15 minuti esatti: un blocco
    fits = blocks.fitting_seconds(10**10)
    assert len(split_blocks(int(fits * rate), rate, available_bytes=10**10)) == 1
    long = split_blocks((BLOCK_THRESHOLD_S + 1) * rate, rate)
    assert all(b.end > b.start for b in long) and long[-1].end == (BLOCK_THRESHOLD_S + 1) * rate
    assert blocks.output_bytes(4, 2, 100) == 4 * 2 * 100 * 4
    assert blocks.fitting_seconds(1) == 0.0 and blocks.fitting_seconds(None) == float("inf")
    assert blocks.memory_for_blocks(10, 20) == 0 and blocks.memory_for_blocks(None, 20) is None


def test_block_accumulator_lives_on_disk_and_leaves_nothing_behind(tmp_path: Path, monkeypatch):
    import gc
    import tempfile

    from stemforge.worker import passes

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    assert type(passes._accumulator((2, 8), on_disk=False)) is np.ndarray  # un blocco: RAM
    acc = passes._accumulator((2, 1000), on_disk=True)
    assert isinstance(acc, np.memmap) and not acc.any()
    acc[:, :10] += 1.0
    assert float(acc.sum()) == 20.0
    del acc
    gc.collect()
    assert list(tmp_path.iterdir()) == []  # il file temporaneo sparisce con l'array
