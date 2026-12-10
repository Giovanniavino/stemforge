"""T6 macchine simulate su Windows: RAM limitata da un Job Object, 2 core.

Il figlio (machine_child.py) si restringe da sé e riferisce cosa vede;
qui si confronta con il limite imposto. Disco lento, swap e stima
onesta richiedono pesi veri e ore: restano fuori (vedi STATO_FASE4).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Job Object e affinità: Windows")

CHILD = Path(__file__).parent / "machine_child.py"
GIB = 2**30


def _child(*args: str) -> dict:
    done = subprocess.run([sys.executable, str(CHILD), *args], capture_output=True,
                          text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("limit", [256 * 2**20, 4 * GIB, 8 * GIB], ids=["256M", "4G", "8G"])
def test_engine_sees_the_job_memory_limit(limit):
    from stemforge.engine import device

    free = device.available_memory_bytes()
    # con meno RAM libera del doppio del limite il confronto non distingue nulla
    if free is None or free < 2 * limit:
        pytest.skip(f"RAM libera {free} troppo poca per provare un limite di {limit}")
    seen = _child("mem", str(limit))["engine"]
    assert seen is not None and seen <= limit, f"il motore crede di avere {seen} byte su {limit}"


def test_fake_job_on_two_cores_uses_two_threads(tmp_path: Path, mix_44k: Path):
    report = _child("cpu", "3", str(mix_44k), str(tmp_path / "out"))
    assert report["stems"], "il job su 2 core non ha scritto stem"
    assert report["torch_threads"] <= 2, report
