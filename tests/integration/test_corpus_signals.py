"""Corpus estremo, segnali limite (T2b) attraverso la pipeline col backend finto.

Offset DC, clipping oltre 0 dBFS nei float, un solo impulso, rumore a
fondo scala, silenzio assoluto: niente normalizzazione né filtri (§5.7
regola 5), quindi stessa lunghezza in campioni, stesso sample rate e
somma degli stem = mix (§10.2), anche dopo il resampling a 48 kHz.
"""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from stemforge.engine import audio_io

from tests.integration.test_engine_formats import _run, assert_invariant, write

FRAMES = 4000


def _signal(name: str, rate: int) -> np.ndarray:
    """[2, FRAMES] float32 del caso `name`."""
    t = np.arange(FRAMES) / rate
    tone = np.sin(2 * np.pi * 440.0 * t)
    rng = np.random.default_rng(seed=3)
    audio = np.zeros((2, FRAMES))
    if name == "dc":
        audio[:] = 0.5 + 0.1 * tone
    elif name == "dc_only":
        audio[:] = -0.8
    elif name == "clip":
        # +6 dBFS: dentro il PCM_24 degli stem col backend finto (vedi sotto)
        audio[:] = 2.0 * tone
    elif name == "impulse":
        audio[:, FRAMES // 2] = 1.0
    elif name == "impulse_edges":
        audio[0, 0], audio[1, -1] = 1.0, -1.0
    elif name == "noise_full_scale":
        audio = rng.uniform(-1.0, 1.0, (2, FRAMES))
        audio[:, :2] = [[1.0, -1.0], [-1.0, 1.0]]
    elif name == "square_full_scale":
        audio[:] = np.sign(tone) + (tone == 0)
    return audio.astype(np.float32)  # "silence": zeri


CASES = ["dc", "dc_only", "clip", "impulse", "impulse_edges", "noise_full_scale",
         "square_full_scale", "silence"]


@pytest.mark.parametrize("rate", [44100, 48000])
@pytest.mark.parametrize("name", CASES)
def test_extreme_signal_keeps_length_and_reconstructs(tmp_path, fake_backends, name, rate):
    source = write(tmp_path / "brano.wav", _signal(name, rate), rate, "FLOAT")
    result, _ = _run(source, tmp_path, fake_backends)
    assert sf.info(str(result.out_dir / "vocals.wav")).frames == FRAMES
    assert_invariant(result.out_dir, source)


def test_clipping_reaches_the_model_untouched(tmp_path):
    # regola 8: oltre 0 dBFS si conserva, nessun limiter prima del modello
    audio = _signal("clip", 48000)
    loaded = audio_io.load(write(tmp_path / "caldo.wav", audio, 48000, "FLOAT"))
    np.testing.assert_array_equal(loaded.data, audio)


def test_silence_writes_every_stem_and_warns(tmp_path, fake_backends):
    source = write(tmp_path / "muto.wav", _signal("silence", 44100), 44100, "PCM_24")
    result, _ = _run(source, tmp_path, fake_backends)
    stems = sorted(result.out_dir.glob("*.wav"))
    assert len(stems) == 4
    for stem in stems:
        assert not np.any(sf.read(stem)[0])
    assert sum("quasi silenzioso" in w for w in result.warnings) == 4
