"""Assemblaggio e scrittura degli output di un job.

BUILD_SPEC §5.1.1, §5.2.4, §7.3. Qui gli stem tornano al sample rate e
ai canali del sorgente, i residui si calcolano per sottrazione dal mix
originale (esatti per costruzione, §10.2) e tutto finisce su disco via
export/folder.py.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

import numpy as np

from stemforge import __version__
from stemforge.engine import audio_io
from stemforge.engine.planner import Pass, Plan, subtraction_terms
from stemforge.export import folder
from stemforge.model.job import JobResult, SeparationJob, StemFile
from stemforge.model.stem import StemKind
from stemforge.worker import protocol
from stemforge.worker.i18n import t

Emit = Callable[[protocol.Message], None]


def sha1_of(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def to_original(audio: np.ndarray, source: audio_io.SourceAudio) -> np.ndarray:
    out = audio_io.resample(audio, audio_io.MODEL_SAMPLERATE, source.samplerate)
    out = audio_io.match_length(out, source.original_frames)
    return audio_io.to_original_channels(out, source.original_channels)


def effective_write(job: SeparationJob, unavailable: list[Pass]) -> tuple[StemKind, ...]:
    """Cosa scrivere davvero: se un 2° stadio è indisponibile, i suoi
    derivati escono dalla lista e al loro posto entra lo stem base
    (§5.2.4: "drums.wav invece di kick e snare")."""
    write: list[StemKind] = list(job.wanted)
    for p in unavailable:
        if p.backend == "dereverb":
            continue  # la voce resta com'è, nessuna sostituzione
        removed_at: int | None = None
        for kind in p.needed:
            if kind in write:
                index = write.index(kind)
                removed_at = index if removed_at is None else min(removed_at, index)
                write.remove(kind)
        assert p.input_stem is not None
        if p.input_stem not in write:
            write.insert(removed_at if removed_at is not None else len(write), p.input_stem)
    return tuple(write)


def _residuals(
    write: tuple[StemKind, ...],
    mix: np.ndarray,
    out: dict[StemKind, np.ndarray],
    stems: dict[StemKind, np.ndarray],
    vocals_stage1: np.ndarray | None,
    source: audio_io.SourceAudio,
) -> None:
    if StemKind.INSTRUMENTAL in write:
        assert vocals_stage1 is not None
        out[StemKind.INSTRUMENTAL] = mix - vocals_stage1
    if StemKind.OTHER in write:
        terms = subtraction_terms(write)
        if not terms and StemKind.OTHER in stems:
            # `other` da solo: viene dal sotto-modello dedicato (§5.3)
            out[StemKind.OTHER] = to_original(stems[StemKind.OTHER], source)
        else:
            acc = mix.copy()
            for term in terms:
                if term == StemKind.VOCALS and vocals_stage1 is not None:
                    acc -= vocals_stage1
                else:
                    acc -= out[term]
            out[StemKind.OTHER] = acc


def assemble_outputs(
    write: tuple[StemKind, ...],
    source: audio_io.SourceAudio,
    stage1: dict[StemKind, np.ndarray],
    stems: dict[StemKind, np.ndarray],
) -> dict[StemKind, np.ndarray]:
    """Porta gli stem al sample rate/canali originali e calcola i
    residui per sottrazione dal mix originale (esatti per costruzione).

    SVUOTA `stage1` e `stems` (resta solo `other`, se va scritto): ogni stem a 44.1 kHz si libera appena
    convertito, perché qui sta il picco di RAM dei brani lunghi (§6.1)."""
    mix = audio_io.to_original_channels(source.data, source.original_channels)
    # la sottrazione usa la voce del 1° stadio (wet), §5.2.3
    vocals = stage1.get(StemKind.VOCALS)
    same_vocals = vocals is not None and stems.get(StemKind.VOCALS) is vocals
    stage1.clear()
    for kind in [k for k in stems if k not in write]:
        del stems[kind]  # mai scritti (es. `best` calcola tutte le sorgenti)
    out: dict[StemKind, np.ndarray] = {}
    for kind in write:
        if kind not in (StemKind.OTHER, StemKind.INSTRUMENTAL):
            out[kind] = to_original(stems.pop(kind), source)
    if StemKind.INSTRUMENTAL in write or StemKind.OTHER in write:
        if same_vocals and StemKind.VOCALS in out:
            vocals = out[StemKind.VOCALS]  # già riportata: un resampling in meno
        elif vocals is not None:
            vocals = to_original(vocals, source)
        _residuals(write, mix, out, stems, vocals, source)
    return out


def _write_files(
    job: SeparationJob,
    write: tuple[StemKind, ...],
    source: audio_io.SourceAudio,
    out_dir: Path,
    outputs: dict[StemKind, np.ndarray],
    wet: np.ndarray | None,
) -> list[folder.WrittenStem]:
    wet_out = to_original(wet, source) if wet is not None else None
    stems = [outputs[kind] for kind in write] + ([wet_out] if wet_out is not None else [])
    # D-a: oltre 0 dBFS il PCM taglia; il WAV passa a float per tutto il job
    # (stessa profondità in ogni traccia della DAW). Il FLAC il float non lo fa.
    subtype = "FLOAT" if job.fmt == "wav" and any(folder.peak_dbfs(a) > 0.0 for a in stems) else "PCM_24"
    written = [
        folder.write_stem(out_dir, kind, outputs[kind], source.samplerate, job.fmt, subtype=subtype)
        for kind in write
    ]
    if wet_out is not None:
        written.append(folder.write_stem(out_dir, StemKind.VOCALS, wet_out, source.samplerate, job.fmt,
                                         filename=f"vocals_wet.{job.fmt}", subtype=subtype))
    return written


def write_all(
    job: SeparationJob,
    write: tuple[StemKind, ...],
    source: audio_io.SourceAudio,
    out_dir: Path,
    outputs: dict[StemKind, np.ndarray],
    wet: np.ndarray | None,
    plan_: Plan,
    warnings: list[str],
    emit: Emit,
) -> JobResult:
    emit(protocol.Phase(label=t("phase.writing"), pass_index=len(plan_.passes) + 1,
                        pass_count=len(plan_.passes) + 1))
    written = _write_files(job, write, source, out_dir, outputs, wet)
    dereverb_applied = wet is not None
    as_float = job.fmt == "wav" and any(w.peak_dbfs > 0.0 for w in written)
    for w in written:
        if w.nearly_silent:
            warnings.append(t("warn.nearly_silent", file=w.path.name, peak=f"{w.peak_dbfs:.0f}"))
        elif w.peak_dbfs > 0.0:  # D-a: nel WAV float il picco resta, nel FLAC a 24 bit è tagliato
            key = "warn.float32" if as_float else "warn.clipped"
            warnings.append(t(key, file=w.path.name, peak=f"{w.peak_dbfs:+.1f}"))
    folder.write_manifest(
        out_dir=out_dir,
        source_name=job.source.name,
        source_sha1=sha1_of(job.source),
        duration_s=round(source.duration_s, 3),
        samplerate=source.samplerate,
        channels=source.original_channels,
        backend="demucs",
        model=plan_.first_stage_model,
        quality=job.quality,
        version=__version__,
        written=written,
        dereverb=dereverb_applied,
        bit_depth=32 if as_float else folder.BIT_DEPTH,
    )
    return JobResult(
        out_dir=out_dir,
        stems=tuple(
            StemFile(w.kind, w.path.name, round(w.peak_dbfs, 2), round(w.rms_dbfs, 2))
            for w in written
        ),
        warnings=tuple(warnings),
    )
