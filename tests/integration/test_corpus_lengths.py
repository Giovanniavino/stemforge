"""Corpus estremo, lunghezze limite (T2a): dal file vuoto ai 30 minuti.

0 campioni, 1 campione, meno di un segmento del modello, multipli esatti
del segmento ±1 campione: la pipeline (backend finto) restituisce stem
della stessa lunghezza in campioni e la somma ricostruisce il mix
(§5.7 regola 2, §10.2). Al limite dei 30 minuti (regola 6) conta solo
la durata: il file oltre si rifiuta dall'intestazione, senza decodificarlo.
"""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from stemforge.engine import audio_io, decode
from stemforge.engine.contract import PRESETS
from stemforge.engine.errors import TooLongError, UnsupportedFormatError
from stemforge.model.stem import StemKind as K
from stemforge.worker.pipeline import run_job

from tests.integration.test_engine_formats import _job, _run, assert_invariant, write

SEGMENT_S = PRESETS["balanced"].segment_s


def _noise(frames: int, rate: int) -> np.ndarray:
    rng = np.random.default_rng(seed=frames)
    t = np.arange(frames) / rate
    return np.stack([0.3 * np.sin(2 * np.pi * 220.0 * t), 0.2 * rng.standard_normal(frames)]
                    ).astype(np.float32)


def _segment_frames(rate: int, k: int) -> int:
    return int(round(k * SEGMENT_S * rate))


# (rate, frames): i bordi a 44.1 kHz sono quelli del modello; a 48 kHz
# passano anche dal round-trip di resampling, dove 1 campione è il caso peggiore
LENGTHS = (
    [(44100, n) for n in (1, 2, 1000)]
    + [(44100, _segment_frames(44100, k) + d) for k in (1, 2) for d in (-1, 0, 1)]
    + [(48000, n) for n in (1, 2, 1000)]
    + [(48000, _segment_frames(48000, 1) + d) for d in (-1, 0, 1)]
)


@pytest.mark.parametrize(("rate", "frames"), LENGTHS, ids=lambda v: str(v))
def test_extreme_lengths_round_trip_to_the_sample(tmp_path, fake_backends, rate, frames):
    source = write(tmp_path / "brano.wav", _noise(frames, rate), rate, "FLOAT")
    result, _ = _run(source, tmp_path, fake_backends)
    for kind in (K.VOCALS, K.DRUMS, K.BASS, K.OTHER):
        info = sf.info(str(result.out_dir / f"{kind.value}.wav"))
        assert (info.frames, info.samplerate) == (frames, rate), kind.value
    assert_invariant(result.out_dir, source)


# FLAC e MP3 vuoti libsndfile li scrive da 0 byte: sono in test_corpus_broken
@pytest.mark.parametrize(("fmt", "subtype"), [("wav", "PCM_16"), ("aiff", "PCM_16"),
                                              ("ogg", "VORBIS")])
def test_zero_samples_is_refused_before_the_model(tmp_path, fake_backends, fmt, subtype):
    # il caricamento è già in test_engine_decode::test_empty_file_says_so;
    # qui la pipeline: niente modello e niente cartella di output
    source = write(tmp_path / f"vuoto.{fmt}", np.zeros((2, 0), np.float32), 44100, subtype)
    cache, fake = fake_backends()
    with pytest.raises(UnsupportedFormatError) as info:
        run_job(_job(source, tmp_path / "out"), lambda m: None, backends=cache)
    assert info.value.key == "err.empty"
    assert not fake.calls
    assert not (tmp_path / "out").exists()


# -- il limite dei 30 minuti, su un WAV vero (mono 8 kHz: 29 MB) --------------

RATE_30 = 8000
LIMIT_FRAMES = audio_io.MAX_DURATION_S * RATE_30


def _silent_wav(path, frames: int):
    sf.write(path, np.zeros(frames, np.int16), RATE_30, subtype="PCM_16")
    return path


@pytest.mark.parametrize(("frames", "minutes"), [
    (LIMIT_FRAMES + 1, 31),  # 30:00 e un campione
    (LIMIT_FRAMES + RATE_30, 31),  # 30:01
])
def test_over_thirty_minutes_is_refused_from_the_header(tmp_path, monkeypatch, frames, minutes):
    source = _silent_wav(tmp_path / "lungo.wav", frames)

    def never(path):
        raise AssertionError("decodificato un file da rifiutare")

    monkeypatch.setattr(decode, "read", never)
    with pytest.raises(TooLongError) as info:
        audio_io.load(source)
    assert info.value.key == "err.too_long" and info.value.params["minutes"] == minutes


@pytest.mark.parametrize("frames", [LIMIT_FRAMES - RATE_30, LIMIT_FRAMES])  # 29:59, 30:00
def test_up_to_thirty_minutes_is_accepted(tmp_path, frames):
    source = _silent_wav(tmp_path / "lungo.wav", frames)
    assert decode.probe_duration(source) == frames / RATE_30
    loaded = audio_io.load(source)
    assert loaded.original_frames == frames and loaded.samplerate == RATE_30
