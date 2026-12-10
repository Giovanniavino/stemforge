"""T1: il pianificatore su TUTTO lo spazio (stem × preset × de-riverbero).

Lo spazio è piccolo (2^15 sottoinsiemi × 3 preset × 2), quindi niente
campionamento: ogni piano si confronta con le regole di §5.1 scritte qui
da capo, non copiate da planner.py.
"""

from __future__ import annotations

import itertools
import math
from pathlib import Path

from stemforge.engine.planner import DEFAULT_RATES, MODEL_6S, MODEL_FT, estimate_seconds, plan
from stemforge.model.job import QUALITIES, SeparationJob
from stemforge.model.stem import SPECS, StemKind as K

ALL = tuple(K)
DRUM_PARTS = {k for k in ALL if SPECS[k].derives_from == K.DRUMS}
VOCAL_PARTS = {k for k in ALL if SPECS[k].derives_from == K.VOCALS}
INFERRED = {K.VOCALS, K.DRUMS, K.BASS, K.GUITAR, K.PIANO}  # other e instrumental: per sottrazione


def _subsets():
    for size in range(1, len(ALL) + 1):
        yield from itertools.combinations(ALL, size)


def _expected_targets(wanted: set[K], dereverb: bool) -> set[K]:
    targets = (wanted & INFERRED) | {SPECS[k].derives_from for k in wanted if k in DRUM_PARTS | VOCAL_PARTS}
    if K.INSTRUMENTAL in wanted or dereverb:
        targets.add(K.VOCALS)
    return targets


def _check(wanted_order: tuple[K, ...], quality: str, dereverb: bool) -> None:
    job = SeparationJob(source=Path("x.wav"), wanted=wanted_order, quality=quality,
                        out_dir=Path("out"), dereverb_vocals=dereverb)
    p = plan(job)
    wanted = set(wanted_order)
    first, *second = p.passes
    targets = _expected_targets(wanted, dereverb)
    where = f"{sorted(wanted)} {quality} dereverb={dereverb}"

    assert first.backend == "demucs4" and first.input_stem is None, where
    assert p.write == wanted_order, where
    if targets & {K.GUITAR, K.PIANO}:
        assert (first.model, first.mode, first.units) == (MODEL_6S, "full", 1.0), where
        assert set(first.needed) == targets, where
    else:
        assert first.model == MODEL_FT, where
        # nessun sotto-modello superfluo: solo ciò che serve, o `other` se non serve nulla
        assert set(first.needed) == (targets or {K.OTHER}), where
        if quality == "best":
            assert (first.mode, first.units) == ("full", 4.0), where
        else:
            assert (first.mode, first.units) == ("partial", float(len(first.needed))), where
            assert first.units <= 3, where  # i quattro classici non chiedono mai il bag intero

    expected_second = []
    if wanted & DRUM_PARTS:
        expected_second.append(("drumsplit", K.DRUMS, tuple(sorted(wanted & DRUM_PARTS))))
    if dereverb:
        expected_second.append(("dereverb", K.VOCALS, (K.VOCALS,)))
    if wanted & VOCAL_PARTS:  # dopo il de-riverbero: il dettaglio voce lavora sulla voce asciutta
        expected_second.append(("vocalsplit", K.VOCALS, tuple(sorted(wanted & VOCAL_PARTS))))
    assert [(s.backend, s.input_stem, s.needed) for s in second] == expected_second, where

    seconds = estimate_seconds(p, 180.0, DEFAULT_RATES)
    assert math.isfinite(seconds) and seconds > 0, where


def test_every_combination_of_stems_presets_and_dereverb():
    count = 0
    for wanted in _subsets():
        for quality, dereverb in itertools.product(QUALITIES, (False, True)):
            _check(wanted, quality, dereverb)
            count += 1
    assert count == (2 ** len(ALL) - 1) * len(QUALITIES) * 2


def test_the_order_of_the_request_is_the_order_on_disk():
    wanted = (K.OTHER, K.KICK, K.VOCALS, K.DRUMS)
    assert plan(SeparationJob(source=Path("x.wav"), wanted=wanted, quality="fast",
                              out_dir=Path("out"))).write == wanted
