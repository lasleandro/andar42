"""Fail unless both TLS stacks of the runtime image can offer the hybrid post-quantum key exchange.

Ported from Kirya Core and adapted to psycopg 3. Run in CI and by the image build, so a base image or a driver pin
that goes back to OpenSSL below 3.5 stops the build.
  1. The interpreter's OpenSSL (outgoing HTTPS to Google Workspace, Gemini and Azure).
  2. The OpenSSL bundled inside the psycopg-binary wheel (the database link): read from its own libcrypto, because the
     driver does not expose it. A psycopg using the system libpq (no bundled libs) is checked through the system OpenSSL only.
"""

import ctypes
import glob
import os
import re
import ssl
import sys

MINIMUM = (3, 5, 0)


def _parse(text: str) -> tuple[int, int, int]:
    found = re.search(r"OpenSSL (\d+)\.(\d+)\.(\d+)", text)
    if not found:
        raise SystemExit(f"cannot read an OpenSSL version from {text!r}")
    return tuple(int(part) for part in found.groups())  # type: ignore[return-value]


def bundled_psycopg_openssl() -> str | None:
    import psycopg

    libs = os.path.join(os.path.dirname(os.path.dirname(psycopg.__file__)), "psycopg_binary.libs")
    candidates = sorted(glob.glob(os.path.join(libs, "libcrypto*")))
    if not candidates:
        return None
    library = ctypes.CDLL(candidates[0])
    library.OpenSSL_version.restype = ctypes.c_char_p
    return library.OpenSSL_version(0).decode()


def main() -> int:
    failures = []
    interpreter = ssl.OPENSSL_VERSION
    print(f"interpreter: {interpreter}")
    if _parse(interpreter) < MINIMUM:
        failures.append(f"interpreter OpenSSL {interpreter} is below 3.5")
    driver = bundled_psycopg_openssl()
    print(f"psycopg bundled: {driver or 'none (system libpq)'}")
    if driver is not None and _parse(driver) < MINIMUM:
        failures.append(f"psycopg bundled {driver} is below 3.5")
    for failure in failures:
        print(f"FAIL: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
