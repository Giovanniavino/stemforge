"""T3c: quello che mutmut su assemble.py e passes.py ha trovato scoperto.
2° stadio (voce principale/cori, batteria), stadio indisponibile, campi del
manifest, fase di scrittura, `other` da solo. Backend finti, niente pesi."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf

from stemforge import __version__
from stemforge.engine import planner
from stemforge.model.manifest import Manifest
from stemforge.model.stem import StemKind as K
from stemforge.worker import protocol
from stemforge.worker.i18n import t
from stemforge.worker.runner import run_job
from tests.integration.conftest import DEFAULT_COEFFS
from tests.integration.test_pipeline_fake import (
    RECONSTRUCTION_LIMIT_DBFS,
    make_job,
    reconstruction_rms_dbfs,
)

LEAD_SHARE = 0.6


class _FakeSecondStage:
    samplerate = 44100

    def __init__(self, name: str, provides: frozenset[K], share: float):
        self.name, self.provides, self.share = name, provides, share

    def separate(self, audio, wanted, on_progress, should_cancel):
        on_progress(1.0)
        return {k: audio * self.share for k in wanted}


def _read(out_dir: Path, name: str) -> np.ndarray:
    data, _sr = sf.read(str(out_dir / name), dtype="float64", always_2d=True)
    return data


def test_vocal_split_gives_lead_and_backing_that_add_up_to_the_voice(mix_44k, tmp_path, fake_backends):
    cache, _fake = fake_backends()
    cache[("vocalsplit", "vocalsplit", "cpu", "balanced")] = _FakeSecondStage(
        "vocalsplit", frozenset({K.LEAD_VOCALS, K.BACKING_VOCALS}), LEAD_SHARE)
    job = make_job(mix_44k, tmp_path / "out", K.LEAD_VOCALS, K.BACKING_VOCALS, K.DRUMS, K.BASS, K.OTHER)
    result = run_job(job, emit=lambda m: None, backends=cache)
    lead = _read(result.out_dir, "lead_vocals.wav")
    backing = _read(result.out_dir, "backing_vocals.wav")
    # cori per sottrazione: voce - principale, non un'altra uscita del modello
    np.testing.assert_allclose(lead, LEAD_SHARE * (lead + backing), atol=1e-4)
    voice = _read(mix_44k.parent, mix_44k.name) * DEFAULT_COEFFS[K.VOCALS]
    np.testing.assert_allclose(lead + backing, voice, atol=1e-4)
    assert reconstruction_rms_dbfs(result.out_dir, mix_44k) < RECONSTRUCTION_LIMIT_DBFS


def test_drum_split_writes_its_pieces(mix_44k, tmp_path, fake_backends):
    cache, _fake = fake_backends()
    cache[("drumsplit", "drumsplit", "cpu", "balanced")] = _FakeSecondStage(
        "drumsplit", frozenset({K.KICK, K.SNARE}), 0.25)
    result = run_job(make_job(mix_44k, tmp_path / "out", K.KICK, K.SNARE, K.VOCALS),
                     emit=lambda m: None, backends=cache)
    assert [s.file for s in result.stems] == ["kick.wav", "snare.wav", "vocals.wav"]
    drums = _read(mix_44k.parent, mix_44k.name) * DEFAULT_COEFFS[K.DRUMS]
    np.testing.assert_allclose(_read(result.out_dir, "kick.wav"), 0.25 * drums, atol=1e-4)


def test_unavailable_vocal_split_puts_vocals_where_the_first_derived_was(mix_44k, tmp_path,
                                                                         fake_backends):
    # anche il de-riverbero manca: deve passare oltre, non fermare le sostituzioni
    cache, _fake = fake_backends()
    # i cori vengono tolti per primi (ordine del piano): la voce va al posto
    # del PRIMO derivato nella lista dell'utente, non dell'ultimo tolto
    job = make_job(mix_44k, tmp_path / "out", K.DRUMS, K.BACKING_VOCALS, K.BASS, K.LEAD_VOCALS,
                   dereverb=True)
    result = run_job(job, emit=lambda m: None, backends=cache)
    assert [s.file for s in result.stems] == ["drums.wav", "vocals.wav", "bass.wav"]
    assert t("warn.unavailable.vocalsplit") in result.warnings
    assert t("warn.unavailable.dereverb") in result.warnings


def test_manifest_and_result_describe_the_job(mix_44k, tmp_path, fake_backends):
    cache, _fake = fake_backends()
    job = make_job(mix_44k, tmp_path / "out", K.VOCALS, K.DRUMS)
    result = run_job(job, emit=lambda m: None, backends=cache)
    manifest = Manifest.from_json((result.out_dir / "manifest.json").read_text(encoding="utf-8"))
    info = sf.info(str(mix_44k))
    assert manifest.source.name == mix_44k.name
    assert manifest.source.sha1 == hashlib.sha1(mix_44k.read_bytes()).hexdigest()
    assert manifest.source.duration_s == round(info.frames / info.samplerate, 3)
    assert (manifest.engine.backend, manifest.engine.quality, manifest.engine.version) == (
        "demucs", "balanced", __version__)
    assert manifest.dereverb is False
    assert result.stems == manifest.stems  # stessi tipi, file, picchi e RMS a 2 decimali
    assert [s.kind for s in result.stems] == [K.VOCALS, K.DRUMS]


def test_writing_phase_is_the_last_pass(mix_44k, tmp_path, fake_backends):
    cache, _fake = fake_backends()
    job = make_job(mix_44k, tmp_path / "out", K.VOCALS, K.DRUMS)
    messages: list = []
    run_job(job, emit=messages.append, backends=cache)
    writing = [m for m in messages if isinstance(m, protocol.Phase) and m.label == t("phase.writing")]
    total = len(planner.plan(job).passes) + 1
    assert [(m.pass_index, m.pass_count) for m in writing] == [(total, total)]


def test_nearly_silent_warning_names_the_file_and_its_peak(mix_44k, tmp_path, fake_backends):
    cache, _fake = fake_backends(coeffs={**DEFAULT_COEFFS, K.DRUMS: 1e-5})
    result = run_job(make_job(mix_44k, tmp_path / "out", K.VOCALS, K.DRUMS),
                     emit=lambda m: None, backends=cache)
    drums = next(s for s in result.stems if s.kind == K.DRUMS)
    assert t("warn.nearly_silent", file="drums.wav", peak=f"{drums.peak_dbfs:.0f}") in result.warnings


def test_other_alone_comes_from_its_own_model_not_from_the_mix(mix_44k, tmp_path, fake_backends):
    cache, _fake = fake_backends()
    result = run_job(make_job(mix_44k, tmp_path / "out", K.OTHER), emit=lambda m: None, backends=cache)
    other = _read(result.out_dir, "other.wav")
    np.testing.assert_allclose(other, DEFAULT_COEFFS[K.OTHER] * _read(mix_44k.parent, mix_44k.name),
                               atol=1e-4)


def test_cancel_reaches_the_second_stage(mix_44k, tmp_path, fake_backends):
    import pytest

    from stemforge.engine.contract import CancelledError
    from tests.integration.conftest import FakeDemucs

    class CountingSplit(FakeDemucs):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.progress: list[float] = []

        def separate(self, audio, wanted, on_progress, should_cancel):
            return super().separate(audio, wanted, lambda v: (self.progress.append(v), on_progress(v)),
                                    should_cancel)

    cache, _first = fake_backends()
    vocalsplit = CountingSplit(coeffs={K.LEAD_VOCALS: LEAD_SHARE}, sources=(K.LEAD_VOCALS,))
    cache[("vocalsplit", "vocalsplit", "cpu", "balanced")] = vocalsplit
    job = make_job(mix_44k, tmp_path / "out", K.LEAD_VOCALS, K.BACKING_VOCALS)
    with pytest.raises(CancelledError):  # annullato mentre gira il 2° stadio
        run_job(job, emit=lambda m: None, should_cancel=lambda: len(vocalsplit.progress) >= 2,
                backends=cache)
    assert len(vocalsplit.progress) == 2, "il 2° stadio deve fermarsi al chunk dopo l'annullamento"


def test_get_backend_reuses_the_cache_and_builds_with_the_device_quality(monkeypatch):
    from stemforge.engine.contract import effective_quality
    from stemforge.worker import passes

    built: list[tuple] = []
    monkeypatch.setattr(passes, "create_backend", lambda *args: built.append(args) or object())
    cached = object()
    cache = {("demucs4", "htdemucs_ft", "cpu", "best"): cached}
    assert passes.get_backend(cache, "demucs4", "htdemucs_ft", "cpu", "best") is cached
    assert built == []  # mai ricostruire un modello già in memoria
    fresh = passes.get_backend(cache, "demucs4", "htdemucs_ft", "cuda", "balanced")  # fp16 solo qui
    assert built == [("demucs4", "htdemucs_ft", "cuda", effective_quality("balanced", "cuda"))]
    assert cache[("demucs4", "htdemucs_ft", "cuda", "balanced")] is fresh
