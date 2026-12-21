"""Rule 1 of docs/CRYPTO_INVENTORY_2026-12-21.md: cryptographic primitives are used only inside `backend/app/core/crypto`.

Business code asks the central module for an envelope, a password hash, a keyed digest, a signature check or a token; it
does not pick a cipher, a MAC or a JOSE library. That is what lets the algorithm change in one place.

`hashlib` is not listed: the platform stores SHA-256 digests of random opaque tokens and fingerprints of non-secret text,
and a digest of a high-entropy value is not a keyed primitive. A digest of a low-entropy secret, or a keyed one, goes
through `crypto.tokens` or `crypto.passwords`.
"""

import ast
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
CENTRAL = BACKEND / "app" / "core" / "crypto"

#: Top-level packages that carry a primitive. `cryptography` is allowed for X.509 and key handling nowhere in the backend.
FORBIDDEN = {"cryptography", "Crypto", "Cryptodome", "bcrypt", "passlib", "argon2", "nacl", "jwt", "jose", "hmac", "pyotp"}

#: Modules that may import a listed package, with the reason. Keep this short; every line is a place the algorithm cannot change in one step.
ALLOWED: dict[str, tuple[str, ...]] = {}


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


def test_primitives_are_imported_only_by_the_central_module():
    """A scan of the backend is the only way to prove that no module outside `core/crypto` imports a primitive."""
    offenders = []
    for path in sorted(BACKEND.rglob("*.py")):
        if CENTRAL in path.parents:
            continue
        relative = path.relative_to(BACKEND.parent).as_posix()
        banned = (_imports(path) & FORBIDDEN) - set(ALLOWED.get(relative, ()))
        if banned:
            offenders.append(f"{relative}: {', '.join(sorted(banned))}")
    assert not offenders, "cryptographic primitives outside backend/app/core/crypto:\n" + "\n".join(offenders)


def test_every_allowed_exception_is_still_needed():
    stale = [relative for relative, packages in ALLOWED.items()
             if not set(packages) <= _imports(BACKEND.parent / relative)]
    assert not stale, f"remove these from ALLOWED, they no longer import the package: {stale}"
