"""Livelli degli stem nel manifest (picco, RMS) e i pezzi con cui si misurano (T3b)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from stemforge.export import folder


def test_dbfs_of_known_values():
    assert folder.dbfs(1.0) == 0.0
    assert folder.dbfs(0.5) == pytest.approx(20 * math.log10(0.5))
    assert folder.dbfs(0.0) == folder.dbfs(-1.0) == folder.dbfs(1e-9) == -120.0  # pavimento


@pytest.mark.parametrize("shape", [(2, 23), (1, 23), (3, 5), (2, 7)])
def test_levels_in_small_pieces_match_the_whole(monkeypatch, shape):
    monkeypatch.setattr(folder, "_CHUNK", 7)  # più pezzi per canale, l'ultimo corto
    audio = np.random.default_rng(5).uniform(-0.5, 0.5, shape).astype(np.float32)
    audio[0, 0] = 0.9  # il picco sul primo campione: un pezzo che parte da 1 lo perde
    audio[-1, -1] = -0.8
    assert folder.peak_dbfs(audio) == folder.dbfs(float(np.float32(0.9)))
    rms = math.sqrt(float(np.mean(audio.astype(np.float64) ** 2)))
    assert folder.rms_dbfs(audio) == pytest.approx(folder.dbfs(rms), abs=1e-9)


def test_levels_of_silence_and_of_nothing():
    assert folder.peak_dbfs(np.zeros((2, 10), np.float32)) == -120.0
    assert folder.rms_dbfs(np.zeros((2, 0), np.float32)) == -120.0
    assert folder.peak_dbfs(np.zeros((2, 0), np.float32)) == -120.0
    assert folder.rms_dbfs(np.full((1, 4), 0.5, np.float32)) == pytest.approx(folder.dbfs(0.5))


@pytest.mark.parametrize("fmt", ["wav", "flac"])
def test_stem_files_are_24_bit_and_whole(tmp_path, monkeypatch, fmt):
    import soundfile as sf

    from stemforge.model.stem import StemKind

    monkeypatch.setattr(folder, "_CHUNK", 7)  # la scrittura a pezzi deve ricomporre lo stem
    audio = np.random.default_rng(9).uniform(-0.5, 0.5, (2, 23)).astype(np.float32)
    written = folder.write_stem(tmp_path, StemKind.DRUMS, audio, 48000, fmt)
    assert written.path == tmp_path / f"drums.{fmt}"
    info = sf.info(str(written.path))
    assert (info.subtype, info.format, info.samplerate, info.frames) == ("PCM_24", fmt.upper(), 48000, 23)
    back, _ = sf.read(str(written.path), dtype="float32", always_2d=True)
    assert np.abs(back.T - audio).max() < 1e-6
    other = folder.write_stem(tmp_path, StemKind.VOCALS, audio, 48000, fmt, filename=f"vocals_wet.{fmt}")
    assert other.path.name == f"vocals_wet.{fmt}"
    quiet = folder.write_stem(tmp_path, StemKind.BASS, audio * 0, 48000, fmt)
    assert quiet.nearly_silent and not written.nearly_silent


def test_manifest_reads_back_what_was_written(tmp_path):
    import re

    from stemforge.model.manifest import Manifest
    from stemforge.model.stem import StemKind

    stem = folder.WrittenStem(kind=StemKind.DRUMS, path=tmp_path / "drums.wav",
                              peak_dbfs=-1.23456, rms_dbfs=-20.98765, nearly_silent=False)
    path = folder.write_manifest(tmp_path, "brano è.mp3", "ab" * 20, 12.5, 48000, 2, "demucs4",
                                 "htdemucs_ft", "best", "4.0.1", [stem], dereverb=True)
    data = Manifest.from_json(path.read_text(encoding="utf-8"))
    assert (data.source.name, data.source.sha1, data.source.duration_s) == ("brano è.mp3", "ab" * 20, 12.5)
    assert (data.engine.backend, data.engine.model, data.engine.quality, data.engine.version) == (
        "demucs4", "htdemucs_ft", "best", "4.0.1")
    assert [(s.file, s.peak_dbfs, s.rms_dbfs) for s in data.stems] == [("drums.wav", -1.23, -20.99)]
    assert data.dereverb is True
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", data.created_utc)
