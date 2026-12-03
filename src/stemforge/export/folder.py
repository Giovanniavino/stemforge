"""Scrittura degli stem su disco: cartella, WAV/FLAC 24 bit, manifest.

BUILD_SPEC §7.3, §5.7. Regole incorporate:
- nome cartella = sorgente senza estensione; collisione -> " (2)", mai
  sovrascrittura silenziosa;
- nomi file = valore di StemKind (Ableton li usa come nome traccia);
- 24 bit PCM, WAV e FLAC (regola 4); WAV float 32 bit se uno stem del job
  supera 0 dBFS, così la somma rifà il mix (D-a, opzione A);
- nessuna normalizzazione (regola 5): qui si scrive, non si tocca;
- i file sono chiusi prima che il chiamante li dichiari pronti (§7.2);
- traccia sotto -60 dBFS: si scrive comunque, con avviso (§10.1).
"""

from __future__ import annotations

import errno
import math
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf

from stemforge.model.job import StemFile
from stemforge.model.manifest import AudioInfo, EngineInfo, Manifest, SourceInfo
from stemforge.model.stem import StemKind

BIT_DEPTH = 24
SILENCE_THRESHOLD_DBFS = -60.0
_FLOOR_DBFS = -120.0  # valore convenzionale per il silenzio digitale


def dbfs(value: float) -> float:
    if value <= 0.0:
        return _FLOOR_DBFS
    return max(_FLOOR_DBFS, 20.0 * math.log10(value))


# Uno stem da 29 minuti pesa ~0,6 GB: misure e scrittura vanno a pezzi,
# mai una copia intera (T8b2).
_CHUNK = 1 << 20


def _chunks(audio: np.ndarray):
    if audio.size == 0:  # reshape(-1, 0) non ha senso: niente pezzi
        return
    for channel in audio.reshape(-1, audio.shape[-1]):
        for start in range(0, channel.size, _CHUNK):
            yield channel[start : start + _CHUNK]


def peak_dbfs(audio: np.ndarray) -> float:
    return dbfs(max((float(np.max(np.abs(c))) for c in _chunks(audio) if c.size), default=0.0))


def rms_dbfs(audio: np.ndarray) -> float:
    if audio.size == 0:
        return _FLOOR_DBFS
    energy = sum(float(np.square(c, dtype=np.float64).sum()) for c in _chunks(audio))
    return dbfs(math.sqrt(energy / audio.size))


_WIN_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)}


def _folder_name(source_name: str) -> str:
    """Nome valido su Windows qualunque cosa arrivi: niente "." o "..",
    caratteri vietati, punto/spazio finali (Windows li toglie) o device."""
    # 120 byte: lascia posto al suffisso e sta sotto MAX_PATH senza percorsi lunghi
    name = Path(source_name).stem.encode("utf-8")[:120].decode("utf-8", "ignore")
    name = _WIN_FORBIDDEN.sub("_", name).rstrip(". ")
    if not name or name.split(".")[0].rstrip(" ").upper() in _WIN_RESERVED:
        name = f"_{name}"
    return name


def allocate_out_dir(base: Path, source_name: str) -> Path:
    """Cartella del job, con suffisso " (2)", " (3)"... in collisione."""
    stem_name = _folder_name(source_name)
    candidate = base / stem_name
    counter = 2
    # prima la base: se è un file, Windows risponde FileExistsError anche al figlio
    # e il ciclo dei suffissi non finirebbe più
    base.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            # crea e controlla in un colpo: due job insieme non prendono la stessa cartella
            candidate.mkdir()
            return candidate
        except FileExistsError:
            candidate = base / f"{stem_name} ({counter})"
            counter += 1


def _raise_if_disk_full(out_dir: Path, audio: np.ndarray, exc: Exception) -> None:
    """libsndfile non dice "disco pieno": dice "errore di scrittura".

    Se dopo il guasto sul volume non c'è più posto per lo stem, la causa
    è quella, e diventa un OSError(ENOSPC) che il worker traduce in un
    messaggio che dice cosa fare (§10.1). Qui non si importa engine (§3).
    """
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return  # già nella forma giusta: lo rilancia il chiamante
    stem_bytes = audio.shape[-1] * audio.shape[0] * (BIT_DEPTH // 8)
    try:
        free = shutil.disk_usage(out_dir).free
    except OSError:
        return  # il volume è sparito: non è un disco pieno
    if free < stem_bytes:
        raise OSError(errno.ENOSPC, f"disco pieno scrivendo in {out_dir}: {exc}") from exc


@dataclass(frozen=True)
class WrittenStem:
    kind: StemKind
    path: Path
    peak_dbfs: float
    rms_dbfs: float
    nearly_silent: bool


def write_stem(
    out_dir: Path,
    kind: StemKind,
    audio: np.ndarray,  # [channels, samples] float32
    samplerate: int,
    fmt: str,
    filename: str | None = None,
    subtype: str = "PCM_24",  # "FLOAT" solo per WAV oltre 0 dBFS (D-a)
) -> WrittenStem:
    name = filename if filename is not None else f"{kind.value}.{fmt}"
    path = out_dir / name
    try:
        with sf.SoundFile(path, "w", samplerate, audio.shape[0], subtype, format=fmt.upper()) as out:
            for start in range(0, audio.shape[-1], _CHUNK):
                out.write(audio[:, start : start + _CHUNK].T)  # soundfile vuole [samples, channels]
    except (RuntimeError, OSError) as exc:
        _raise_if_disk_full(out_dir, audio, exc)
        raise
    peak = peak_dbfs(audio)
    return WrittenStem(
        kind=kind,
        path=path,
        peak_dbfs=peak,
        rms_dbfs=rms_dbfs(audio),
        nearly_silent=peak < SILENCE_THRESHOLD_DBFS,
    )


def write_manifest(
    out_dir: Path,
    source_name: str,
    source_sha1: str,
    duration_s: float,
    samplerate: int,
    channels: int,
    backend: str,
    model: str,
    quality: str,
    version: str,
    written: list[WrittenStem],
    dereverb: bool,
    bit_depth: int = BIT_DEPTH,
) -> Path:
    manifest = Manifest(
        source=SourceInfo(name=source_name, sha1=source_sha1, duration_s=duration_s),
        audio=AudioInfo(samplerate=samplerate, channels=channels, bit_depth=bit_depth),
        engine=EngineInfo(backend=backend, model=model, quality=quality, version=version),
        stems=tuple(
            StemFile(
                kind=w.kind,
                file=w.path.name,
                peak_dbfs=round(w.peak_dbfs, 2),
                rms_dbfs=round(w.rms_dbfs, 2),
            )
            for w in written
        ),
        created_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        dereverb=dereverb,
    )
    path = out_dir / "manifest.json"
    path.write_text(manifest.to_json(), encoding="utf-8")
    return path


def estimate_disk_bytes(n_stems: int, duration_s: float, samplerate: int, channels: int) -> int:
    """Stima dal piano (§10.1): n_stem x durata x byterate, +20% di margine."""
    # shortcut: stima a 24 bit; un brano che passa a WAV float pesa +33%, oltre il
    # margine. Il guasto resta gestito (ENOSPC -> messaggio); da rivedere se capita.
    byterate = samplerate * channels * (BIT_DEPTH // 8)
    return int(n_stems * duration_s * byterate * 1.2)
