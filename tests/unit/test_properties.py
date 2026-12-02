"""T1: proprietà con Hypothesis su protocollo, job, manifest e nomi di cartella.

Andata e ritorno esatte per ogni valore valido; decode del protocollo che
non solleva mai, qualunque riga arrivi dallo stdout del worker.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from stemforge.export.folder import _folder_name
from stemforge.model.job import DEVICES, FORMATS, QUALITIES, SeparationJob, StemFile
from stemforge.model.manifest import AudioInfo, EngineInfo, Manifest, SourceInfo
from stemforge.model.stem import StemKind
from stemforge.worker import protocol

TEXT = st.text()  # unicode qualsiasi, a capo e caratteri di controllo compresi
FLOAT = st.floats(allow_nan=False, allow_infinity=False)

MESSAGES = st.one_of(
    st.builds(protocol.Started, out_dir=TEXT),
    st.builds(protocol.Phase, label=TEXT, pass_index=st.integers(), pass_count=st.integers()),
    st.builds(protocol.Progress, value=FLOAT),
    st.builds(protocol.Warning_, message=TEXT),
    st.builds(protocol.Done, out_dir=TEXT, manifest=TEXT),
    st.builds(protocol.Error, message=TEXT, detail=TEXT),
)

JSON = st.recursive(
    st.none() | st.booleans() | FLOAT | st.integers() | TEXT,
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(TEXT, inner, max_size=3),
    max_leaves=8,
)


@given(MESSAGES)
def test_protocol_round_trips_on_one_line(message):
    line = protocol.encode(message)
    assert "\n" not in line  # una riga per messaggio: il bridge divide su "\n"
    assert protocol.decode(line) == message


@given(st.one_of(
    TEXT,
    st.dictionaries(TEXT, JSON).map(json.dumps),
    st.fixed_dictionaries({"type": JSON}, optional={"out_dir": JSON, "value": JSON}).map(json.dumps),
    st.fixed_dictionaries({"type": st.sampled_from(["started", "phase", "progress", "done"])},
                          optional={"out_dir": JSON, "label": JSON, "x": JSON}).map(json.dumps),
))
def test_protocol_decode_never_raises(line):
    protocol.decode(line)  # righe sporche dallo stdout del figlio: None, mai un'eccezione


@given(
    wanted=st.lists(st.sampled_from(list(StemKind)), min_size=1, unique=True),
    quality=st.sampled_from(QUALITIES),
    fmt=st.sampled_from(FORMATS),
    device=st.sampled_from(DEVICES),
    dereverb=st.booleans(),
    source=TEXT.filter(lambda s: "\x00" not in s),
    out_dir=TEXT.filter(lambda s: "\x00" not in s),
)
def test_job_round_trips(wanted, quality, fmt, device, dereverb, source, out_dir):
    job = SeparationJob(source=Path(source), wanted=tuple(wanted), quality=quality,
                        out_dir=Path(out_dir), fmt=fmt, device=device,
                        dereverb_vocals=dereverb)
    assert SeparationJob.from_json(job.to_json()) == job


MANIFESTS = st.builds(
    Manifest,
    source=st.builds(SourceInfo, name=TEXT, sha1=TEXT, duration_s=FLOAT),
    audio=st.builds(AudioInfo, samplerate=st.integers(), channels=st.integers(),
                    bit_depth=st.integers()),
    engine=st.builds(EngineInfo, backend=TEXT, model=TEXT, quality=TEXT, version=TEXT),
    stems=st.lists(st.builds(StemFile, kind=st.sampled_from(list(StemKind)), file=TEXT,
                             peak_dbfs=FLOAT, rms_dbfs=FLOAT)).map(tuple),
    created_utc=TEXT,
    dereverb=st.booleans(),
)


@given(MANIFESTS)
def test_manifest_round_trips(manifest):
    assert Manifest.from_json(manifest.to_json()) == manifest


WINDOWS_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)}


@settings(max_examples=500)
@given(TEXT, st.sampled_from([".mp3", ".wav", "", ".tar.gz"]))
def test_folder_name_is_always_a_valid_windows_name(stem, suffix):
    name = _folder_name(stem + suffix)
    assert name and name not in (".", "..")
    assert not WINDOWS_FORBIDDEN.search(name)
    assert not name.endswith((".", " "))
    assert name.split(".")[0].rstrip(" ").upper() not in RESERVED
    assert len(name.encode("utf-8")) <= 121  # 120 byte + l'eventuale "_" davanti
