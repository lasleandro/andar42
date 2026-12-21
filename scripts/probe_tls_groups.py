#!/usr/bin/env python3
"""Record the TLS 1.3 key-exchange group each outgoing link negotiates (roadmap §4.4, FC0 step 5).

For every host, runs one handshake with the `openssl` of the project environment, offering what a default
OpenSSL 3.5+ client offers (hybrid `X25519MLKEM768` first, then classical groups), and prints one row per host.
Copy the rows into docs/CRYPTO_INVENTORY_2026-12-21.md with the date. Only a handshake is made: no request, no
credential. Exit 1 when a host could not be reached or did not verify its certificate.

    conda run -n andar42 python scripts/probe_tls_groups.py [host ...]
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

#: The Google endpoints the product calls (Workspace, Gemini, Pub/Sub, sign-in).
GOOGLE_HOSTS = (
    "accounts.google.com",
    "oauth2.googleapis.com",
    "gmail.googleapis.com",
    "www.googleapis.com",
    "sheets.googleapis.com",
    "docs.googleapis.com",
    "chat.googleapis.com",
    "pubsub.googleapis.com",
    "generativelanguage.googleapis.com",
)

OFFERED_GROUPS = "X25519MLKEM768:X25519:P-256"
HYBRID_GROUPS = frozenset({"X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024"})


def openssl_binary() -> str:
    """The `openssl` next to this interpreter (the project environment), else the one on PATH."""
    beside = Path(sys.executable).with_name("openssl")
    return str(beside) if beside.is_file() else (shutil.which("openssl") or "openssl")


def parse_handshake(output: str) -> dict[str, str]:
    """Protocol, group and certificate verification from `openssl s_client -brief` output."""
    fields = {"protocol": r"Protocol version:\s*(\S+)", "group": r"Negotiated TLS1\.3 group:\s*(\S+)",
              "verification": r"Verification:\s*(.+)"}
    found = {key: re.search(pattern, output) for key, pattern in fields.items()}
    return {key: match.group(1).strip() if match else "unknown" for key, match in found.items()}


def probe(host: str, port: int = 443) -> dict[str, str]:
    command = [openssl_binary(), "s_client", "-connect", f"{host}:{port}", "-servername", host,
               "-groups", OFFERED_GROUPS, "-brief", "-verify_return_error"]
    try:
        completed = subprocess.run(command, input="", capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return {"protocol": "unknown", "group": "unknown", "verification": "timeout"}
    return parse_handshake(completed.stdout + completed.stderr)


def main(argv: list[str]) -> int:
    hosts = argv or list(GOOGLE_HOSTS)
    failed = False
    print("| Host | Protocol | Group | Hybrid | Certificate |")
    print("| --- | --- | --- | --- | --- |")
    for host in hosts:
        result = probe(host)
        hybrid = "yes" if result["group"] in HYBRID_GROUPS else "no"
        failed = failed or result["verification"] != "OK"
        print(f"| {host} | {result['protocol']} | {result['group']} | {hybrid} | {result['verification']} |")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
