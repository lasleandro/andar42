"""scripts/probe_tls_groups.py: reading a handshake summary (no network in these tests)."""

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "probe_tls_groups.py"


def _load():
    spec = importlib.util.spec_from_file_location("probe_tls_groups", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_parse_handshake_reads_group_protocol_and_verification():
    output = "Protocol version: TLSv1.3\nCiphersuite: TLS_AES_256_GCM_SHA384\nVerification: OK\nNegotiated TLS1.3 group: X25519MLKEM768\n"
    assert _load().parse_handshake(output) == {"protocol": "TLSv1.3", "group": "X25519MLKEM768", "verification": "OK"}


def test_main_marks_classical_group_and_fails_on_bad_certificate(monkeypatch, capsys):
    probe = _load()
    results = {"a.test": {"protocol": "TLSv1.3", "group": "X25519", "verification": "OK"},
               "b.test": {"protocol": "unknown", "group": "unknown", "verification": "certificate has expired"}}
    monkeypatch.setattr(probe, "probe", lambda host: results[host])
    assert probe.main(["a.test", "b.test"]) == 1
    assert "| a.test | TLSv1.3 | X25519 | no | OK |" in capsys.readouterr().out
