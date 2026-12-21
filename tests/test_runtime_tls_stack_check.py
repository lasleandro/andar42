"""scripts/check_runtime_tls_stack.py: the image build gate on the OpenSSL of the interpreter and of psycopg."""

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_runtime_tls_stack.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_runtime_tls_stack", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_passes_when_both_stacks_are_3_5_or_later(monkeypatch, capsys):
    gate = _load()
    monkeypatch.setattr(gate.ssl, "OPENSSL_VERSION", "OpenSSL 3.5.9 1 Jan 2027")
    monkeypatch.setattr(gate, "bundled_psycopg_openssl", lambda: "OpenSSL 3.5.8 25 Aug 2026")
    assert gate.main() == 0


def test_fails_when_the_driver_bundles_the_old_openssl(monkeypatch, capsys):
    gate = _load()
    monkeypatch.setattr(gate.ssl, "OPENSSL_VERSION", "OpenSSL 3.5.9 1 Jan 2027")
    monkeypatch.setattr(gate, "bundled_psycopg_openssl", lambda: "OpenSSL 1.1.1w  11 Sep 2023")
    assert gate.main() == 1
    assert "psycopg bundled" in capsys.readouterr().err


def test_fails_when_the_interpreter_is_below_3_5(monkeypatch, capsys):
    gate = _load()
    monkeypatch.setattr(gate.ssl, "OPENSSL_VERSION", "OpenSSL 3.0.13 30 Jan 2024")
    monkeypatch.setattr(gate, "bundled_psycopg_openssl", lambda: None)
    assert gate.main() == 1


def test_reads_the_real_bundled_library_of_the_installed_driver():
    gate = _load()
    version = gate.bundled_psycopg_openssl()
    assert version is None or gate._parse(version) >= gate.MINIMUM
