"""T7a: il nome del brano non può portare la cartella d'uscita fuori da
quella scelta, né produrre nomi che Windows rifiuta o reinterpreta (§7.3)."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest

from stemforge.export.folder import allocate_out_dir, write_manifest, write_stem
from stemforge.model.job import FORMATS
from stemforge.model.manifest import Manifest
from stemforge.model.stem import StemKind

_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)}


def _valid_on_windows(name: str) -> bool:
    return (
        bool(name)
        and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        and not name.endswith((".", " "))
        and name.split(".")[0].rstrip(" ").upper() not in _RESERVED
        and len(name.encode("utf-8")) <= 255  # APFS/ext4 contano byte, NTFS meno
    )


HOSTILE = [
    "..mp3",
    "...mp3",
    "..",
    "../../x.mp3",
    "a/../../b.mp3",
    "a\\..\\..\\c.mp3",
    "CON.mp3",
    "nul",
    "NUL.mp3",
    "com1.wav",
    "LPT9.flac",
    "song..mp3",
    "song .mp3",
    'a<b>c:d"e|f?g*h.mp3',
    "\x01ctrl.mp3",
    "🎵 Brano é.mp3",
    "x" * 251 + ".mp3",
    "x" * 252 + ".ra",
    "x" * 255,
    "🎵" * 62 + ".mp3",
]


@pytest.mark.parametrize("base_exists", [True, False], ids=["base", "base-nuova"])
@pytest.mark.parametrize("source_name", HOSTILE, ids=lambda n: repr(n[:16]))
def test_out_dir_stays_inside_base_and_is_valid(tmp_path: Path, source_name: str, base_exists: bool):
    base = tmp_path / "out"
    if base_exists:
        base.mkdir()
    dirs = [allocate_out_dir(base, source_name) for _ in range(3)]
    for out_dir in dirs:
        assert out_dir.parent == base
        assert _valid_on_windows(out_dir.name), out_dir.name
        assert out_dir.is_dir()
    # collisioni: tre cartelle vere, distinte anche dopo la normalizzazione di Windows
    assert len({d.resolve() for d in dirs}) == 3
    assert sorted(p.name for p in base.iterdir()) == sorted(d.name for d in dirs)


def test_names_equal_after_cleanup_still_collide(tmp_path: Path):
    first = allocate_out_dir(tmp_path, "song.mp3")
    second = allocate_out_dir(tmp_path, "song..mp3")
    assert first != second
    assert first.is_dir() and second.is_dir()


def test_plain_names_are_untouched(tmp_path: Path):
    assert allocate_out_dir(tmp_path, "Artista - Brano (Remix) [2024].mp3").name == (
        "Artista - Brano (Remix) [2024]"
    )
    assert allocate_out_dir(tmp_path, "🎵 Brano é.flac").name == "🎵 Brano é"


def test_long_name_leaves_room_under_max_path(tmp_path: Path):
    # senza LongPathsEnabled Windows si ferma a 260 caratteri: il nome
    # della cartella non deve mangiarsi tutto il margine
    out_dir = allocate_out_dir(tmp_path, "x" * 251 + ".mp3")
    written = write_stem(out_dir, StemKind.VOCALS, np.zeros((2, 8), np.float32), 44100,
                         "flac", filename="vocals_wet.flac")
    assert written.path.exists()
    assert len(str(written.path)) - len(str(tmp_path)) <= 150


@pytest.mark.parametrize("fmt", FORMATS)
def test_stem_and_manifest_file_names_are_valid(fmt: str):
    names = [f"{kind.value}.{fmt}" for kind in StemKind] + [f"vocals_wet.{fmt}", "manifest.json"]
    for name in names:
        assert re.fullmatch(r"[a-z_]+\.[a-z]+", name), name
        assert _valid_on_windows(name), name


def test_hostile_source_name_stays_data_in_manifest(tmp_path: Path):
    source = '../../evil"\n<x>.mp3'
    out_dir = allocate_out_dir(tmp_path, source)
    written = [write_stem(out_dir, StemKind.DRUMS, np.zeros((2, 8), np.float32), 44100, "wav")]
    path = write_manifest(out_dir, source, "0" * 40, 1.0, 44100, 2, "cpu", "htdemucs", "fast",
                          "0", written, dereverb=False)
    assert path.parent == out_dir
    assert sorted(p.name for p in out_dir.iterdir()) == ["drums.wav", "manifest.json"]
    assert Manifest.from_json(path.read_text(encoding="utf-8")).source.name == source


@pytest.mark.parametrize(("source", "folder_name"), [
    ("CON .txt.wav", "_CON .txt"),  # Windows ignora lo spazio prima del punto: è ancora CON
    ("CON.foo.wav", "_CON.foo"),  # conta solo la parte prima del primo punto
    ("CONX.wav", "CONX"),
    ("MAX.wav", "MAX"),
    ("a?b*c.wav", "a_b_c"),  # vietati sostituiti uno per uno
    (" CON.wav", " CON"),
    ("a" * 130 + ".wav", "a" * 120),  # 120 byte esatti
])
def test_folder_name_edges(source, folder_name):
    """T3b: casi che i mutanti 'sospetti' di _folder_name lasciavano passare."""
    from stemforge.export.folder import _folder_name

    assert _folder_name(source) == folder_name


def test_out_dir_base_is_created_with_its_parents(tmp_path):
    out = allocate_out_dir(tmp_path / "nuova" / "sotto", "Brano.mp3")
    assert out == tmp_path / "nuova" / "sotto" / "Brano" and out.is_dir()
