"""Corpus estremo, file rotti in modo sistematico (T2c).

Troncati a metà, zero byte, estensione sbagliata, tag ID3 enormi o
corrotti davanti a un mp3, MP3 CBR e VBR. Per ognuno audio_io.load o
legge il file correttamente, o alza un UnsupportedFormatError con una
chiave err.* per l'utente (§10.1): mai un'eccezione grezza, mai un
TooLongError o un NonFiniteAudioError inventati da un'intestazione rotta.

Già coperti altrove, qui non ripetuti: m4a troncato e m4a da zero byte
al livello di FFmpeg (test_ffmpeg_errors), .mka troncato
(test_ffmpeg_matroska), testo e byte a caso (test_ffmpeg_errors).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from stemforge.engine import audio_io, decode
from stemforge.engine.errors import UnsupportedFormatError

from tests.integration.test_engine_formats import _app_ffmpeg, _run, assert_invariant

RATE = 44100
FRAMES = 2 * RATE
TAG_BYTES = 5 * 1024 * 1024
SUBTYPES = {"wav": "PCM_16", "flac": "PCM_16", "aiff": "PCM_16", "ogg": "VORBIS",
            "mp3": "MPEG_LAYER_III"}


def _audio() -> np.ndarray:
    """[FRAMES, 2]: tono + rumore, così anche i codec lossy riempiono il file."""
    t = np.arange(FRAMES) / RATE
    rng = np.random.default_rng(seed=11)
    tone = 0.3 * np.sin(2 * np.pi * 440.0 * t)
    return np.stack([tone + 0.1 * rng.standard_normal(FRAMES)] * 2, axis=1).astype(np.float32)


def _encoded(tmp_path: Path, ext: str) -> bytes:
    if ext == "m4a":
        path = _app_ffmpeg().encode_fixture(_audio().T, RATE, tmp_path / "ref.m4a", "aac")
    else:
        path = tmp_path / f"ref.{ext}"
        sf.write(path, _audio(), RATE, subtype=SUBTYPES[ext])
    return path.read_bytes()


def _mp3(tmp_path: Path, mode: str = "VARIABLE") -> Path:
    path = tmp_path / f"{mode}.mp3"
    with sf.SoundFile(path, "w", RATE, 2, format="MP3", subtype="MPEG_LAYER_III",
                      compression_level=0.5, bitrate_mode=mode) as out:
        out.write(_audio())
    return path


def _put(tmp_path: Path, name: str, data: bytes) -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _load_or_user_error(path: Path):
    """Il SourceAudio, o None dopo aver controllato che l'errore sia per l'utente."""
    try:
        loaded = audio_io.load(path)
    except UnsupportedFormatError as exc:
        assert exc.key in {"err.corrupt", "err.empty"}, exc.key
        assert exc.params["name"] == path.name
        return None
    assert loaded.samplerate == RATE
    assert np.isfinite(loaded.data).all()
    return loaded


# -- zero byte ------------------------------------------------------------------


@pytest.mark.parametrize("ext", ["wav", "flac", "aiff", "ogg", "mp3", "m4a"])
def test_zero_bytes_is_corrupt(tmp_path, ext):
    if ext == "m4a":
        _app_ffmpeg()  # senza FFmpeg l'm4a direbbe err.ffmpeg_missing, giustamente
    path = _put(tmp_path, f"vuoto.{ext}", b"")
    assert decode.probe_duration(path) is None
    with pytest.raises(UnsupportedFormatError) as info:
        audio_io.load(path)
    assert info.value.key == "err.corrupt"


# -- troncati a metà ------------------------------------------------------------


@pytest.mark.parametrize("ext", ["wav", "flac", "aiff", "ogg", "mp3"])
def test_truncated_in_half_reads_what_is_there_or_says_corrupt(tmp_path, ext):
    data = _encoded(tmp_path, ext)
    loaded = _load_or_user_error(_put(tmp_path, f"troncato.{ext}", data[: len(data) // 2]))
    if ext in ("wav", "aiff", "flac"):
        # lossless: si legge la metà che c'è, campione per campione
        assert loaded is not None
        frames = loaded.original_frames
        assert 0.3 * FRAMES < frames < 0.7 * FRAMES
        np.testing.assert_allclose(loaded.data.T, _audio()[:frames], atol=2.0 / 32768)
    elif loaded is not None:
        assert 0 < loaded.original_frames <= FRAMES


@pytest.mark.parametrize("ext", ["wav", "flac", "ogg", "mp3"])
def test_header_only_never_crashes(tmp_path, ext):
    loaded = _load_or_user_error(_put(tmp_path, f"testa.{ext}", _encoded(tmp_path, ext)[:64]))
    assert loaded is None or loaded.original_frames < FRAMES


# -- estensione sbagliata: decide il contenuto, non il nome --------------------

WRONG_NAMES = [("mp3", "wav"), ("wav", "mp3"), ("flac", "ogg"), ("ogg", "flac"),
               ("aiff", "wav"), ("mp3", "m4a"), ("wav", "m4a"), ("m4a", "wav"), ("m4a", "mp3")]


@pytest.mark.parametrize(("real", "named"), WRONG_NAMES, ids=lambda v: str(v))
def test_wrong_extension_reads_like_the_right_one(tmp_path, real, named):
    data = _encoded(tmp_path, real)
    right = audio_io.load(_put(tmp_path, f"giusto.{real}", data))
    wrong = audio_io.load(_put(tmp_path, f"sbagliato.{named}", data))
    assert (wrong.samplerate, wrong.original_frames) == (right.samplerate, right.original_frames)
    np.testing.assert_array_equal(wrong.data, right.data)


# -- tag ID3v2 davanti all'mp3 --------------------------------------------------


def _syncsafe(n: int) -> bytes:
    return bytes([(n >> 21) & 127, (n >> 14) & 127, (n >> 7) & 127, n & 127])


def _id3(size_field: bytes, body: bytes) -> bytes:
    return b"ID3\x04\x00\x00" + size_field + body


def _tag(kind: str) -> bytes:
    if kind == "zeros_5mb":
        return _id3(_syncsafe(TAG_BYTES), bytes(TAG_BYTES))
    if kind == "garbage_5mb":  # dentro il tag anche finti sync MPEG
        noise = np.random.default_rng(5).integers(0, 256, TAG_BYTES, np.uint8).tobytes()
        return _id3(_syncsafe(TAG_BYTES), noise)
    return _id3(b"\xff\xff\xff\xff", bytes(100))  # "not_syncsafe": lunghezza illegale


@pytest.mark.parametrize("kind", ["zeros_5mb", "garbage_5mb", "not_syncsafe"])
def test_mp3_behind_a_huge_or_broken_id3_tag_reads_whole(tmp_path, kind):
    plain = _mp3(tmp_path)
    reference = audio_io.load(plain)
    tagged = _put(tmp_path, f"tag_{kind}.mp3", _tag(kind) + plain.read_bytes())
    assert decode.probe_duration(tagged) == pytest.approx(FRAMES / RATE, abs=0.01)
    loaded = audio_io.load(tagged)
    assert loaded.original_frames == reference.original_frames
    np.testing.assert_array_equal(loaded.data, reference.data)


@pytest.mark.parametrize("kind", ["size_past_eof", "tag_only", "size_eats_audio"])
def test_id3_tag_that_lies_about_its_size_never_crashes(tmp_path, kind):
    audio = _mp3(tmp_path).read_bytes()
    data = {
        "size_past_eof": _id3(_syncsafe(200_000_000), bytes(100)) + audio,
        "tag_only": _id3(_syncsafe(TAG_BYTES), bytes(TAG_BYTES)),
        "size_eats_audio": _id3(_syncsafe(4000), b"") + audio,
    }[kind]
    loaded = _load_or_user_error(_put(tmp_path, f"tag_{kind}.mp3", data))
    assert loaded is None or 0 < loaded.original_frames <= FRAMES


# -- MP3 CBR e VBR ----------------------------------------------------------------


@pytest.mark.parametrize(("mode", "marker"), [("CONSTANT", b"Info"), ("VARIABLE", b"Xing")])
def test_mp3_cbr_and_vbr_keep_length_and_reconstruct(tmp_path, fake_backends, mode, marker):
    path = _mp3(tmp_path, mode)
    assert marker in path.read_bytes()[:200], "il codificatore non ha scritto il modo chiesto"
    loaded = audio_io.load(path)
    assert loaded.original_frames == FRAMES, "intestazione LAME: niente ritardo né padding"
    result, _ = _run(path, tmp_path, fake_backends)
    assert sf.info(str(result.out_dir / "vocals.wav")).frames == FRAMES
    assert_invariant(result.out_dir, path)
