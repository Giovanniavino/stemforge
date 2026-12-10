"""La stima mostrata all'utente (§8.2.1): mai "~1 h 60 min"."""

from __future__ import annotations

import pytest

from stemforge.worker.planning import format_eta


@pytest.mark.parametrize(("seconds", "shown"), [
    (0.2, "~1 s"),
    (89.4, "~89 s"),
    (90, "~2 min"),
    (89 * 60, "~89 min"),
    (90 * 60, "~1 h 30 min"),
    (119.6 * 60, "~2 h 00 min"),  # i minuti arrotondati a 60 fanno un'ora in più
    (3 * 3600 + 59.5 * 60, "~4 h 00 min"),
    (125 * 60, "~2 h 05 min"),
])
def test_eta_is_rounded_once(seconds, shown):
    assert format_eta(seconds) == shown
