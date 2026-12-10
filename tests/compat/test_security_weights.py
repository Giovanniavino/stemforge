"""T7b: pesi e rete. L'hash prima del caricamento e ``weights_only`` sono
in test_deps_compat_checkpoint.py / test_deps_compat_demucs_repo.py (giro
veloce, entrambe le pile); qui: da dove nascono gli URL dei pesi, che la
verifica dei certificati resti accesa, che il motore passi davvero da
compat e che nessun processo parta attraverso una shell. Niente rete."""

from __future__ import annotations

import ast
import os
import re
import ssl
from pathlib import Path

import pytest

pytestmark = pytest.mark.compat

ROOT = Path(__file__).resolve().parents[2]
_BUILT = (ROOT / "packaging" / "dist", ROOT / "packaging" / "build")  # librerie impacchettate, non nostre
SOURCES = sorted((ROOT / "src" / "stemforge").rglob("*.py")) + sorted(
    p for p in (ROOT / "packaging").rglob("*.py") if not any(p.is_relative_to(b) for b in _BUILT))
# ognuna di queste spegne o aggira la verifica TLS, o apre un canale in chiaro
_TLS_OFF = re.compile(
    r"_create_unverified_context|CERT_NONE|check_hostname\s*=\s*False|verify\s*=\s*False"
    r"|PYTHONHTTPSVERIFY|_create_default_https_context|http://"
)


def test_weights_urls_are_https():
    from demucs import pretrained

    urls = pretrained._parse_remote_files(pretrained.REMOTE_ROOT / "files.txt")
    assert urls, "nessun URL dei pesi: l'indice di demucs è cambiato"
    plain = [url for url in urls.values() if not url.startswith("https://")]
    assert plain == []


def test_selftest_probes_the_weights_host_over_https():
    from stemforge.worker import selftest

    assert selftest._WEIGHTS_HOST.startswith("https://")


def test_no_code_turns_certificate_checks_off():
    hits = [
        f"{path.relative_to(ROOT)}:{n}: {line.strip()}"
        for path in SOURCES
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if _TLS_OFF.search(line)
    ]
    assert hits == []


def test_https_stays_verified_after_the_engine_imports(monkeypatch):
    # torch, demucs o un nostro modulo potrebbero sostituire il contesto
    # di default di urllib (quello che usa torch.hub.download_url_to_file)
    import demucs.pretrained  # noqa: F401
    import torch.hub  # noqa: F401

    from stemforge.engine import compat, demucs4, device  # noqa: F401

    for name in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    device.ensure_ca_bundle()
    assert Path(os.environ["SSL_CERT_FILE"]).is_file()
    assert ssl._create_default_https_context is ssl.create_default_context
    context = ssl._create_default_https_context(cafile=os.environ["SSL_CERT_FILE"])
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname


def _shell_launches(tree: ast.AST) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        shell = any(k.arg == "shell" and not (isinstance(k.value, ast.Constant) and k.value.value is False)
                    for k in node.keywords)
        via_os = isinstance(func, ast.Attribute) and getattr(func.value, "id", "") == "os"
        if shell or (via_os and name in ("system", "popen")):
            lines.append(node.lineno)
    return lines


def test_no_process_goes_through_a_shell():
    # "mostra nella cartella" e FFmpeg ricevono il percorso come argomento:
    # con una shell un nome di file diventerebbe un comando
    src = sorted((ROOT / "src" / "stemforge").rglob("*.py"))
    hits = {str(p.relative_to(ROOT)): ln for p in src
            if (ln := _shell_launches(ast.parse(p.read_text(encoding="utf-8"))))}
    assert hits == {}


@pytest.mark.parametrize("code", [
    "import subprocess\nsubprocess.run('x', shell=True)",
    "import subprocess as s\ns.Popen(['x'], shell=1)",
    "import os\nos.system('explorer x')",
    "import os\nos.popen('x')",
])
def test_the_shell_guard_sees_the_usual_forms(code):
    assert _shell_launches(ast.parse(code))


def test_engine_loads_weights_through_the_verified_repo(tmp_path, monkeypatch):
    import demucs.pretrained
    import torch.hub

    from stemforge.engine import compat, demucs4

    class _Model:
        def eval(self):
            return self

    model = _Model()

    def unverified(name):
        raise AssertionError("pesi caricati senza load_checkpoint")

    monkeypatch.setattr(demucs4, "models_dir", lambda: tmp_path)
    monkeypatch.setattr(torch.hub, "set_dir", lambda path: None)
    monkeypatch.setattr(demucs.pretrained, "get_model", unverified)
    monkeypatch.setattr(compat, "get_demucs_model", lambda name: model)
    assert demucs4._load_model("htdemucs_ft") is model
