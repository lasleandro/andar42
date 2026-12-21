"""Central cryptography module, ported from Kirya Core (docs/COPIED_FROM_KIRYA_2026-12-21.md).

Business code imports from `backend.app.core.crypto` only; no other module imports a cryptography library
(tests/test_crypto_boundary.py). It holds the versioned envelope, its tenant-bound form (`tenant`), key resolution,
JWT handling (`jwk`), password hashing, keyed digests (`tokens`) and the PostgreSQL link policy (`transport`).
The rules are in docs/CRYPTO_INVENTORY_2026-12-21.md. References to "CRYPTOGRAPHY-PQC.md" in this package are to
Kirya's guide, whose rules that document restates.
"""

from . import config, jwk, passwords, tenant, tokens, transport
from .envelope import SealedParts, decrypt_field, decrypt_parts, encrypt_field, encrypt_parts, parse
from .errors import (
    CryptoError,
    DecryptionError,
    KeyStoreUnavailableError,
    MalformedEnvelopeError,
    UnknownKeyError,
    UnsupportedVersionError,
)
from .jwk import TokenClaimsError, TokenError, TokenExpiredError
from .keyring import Keyring, SecretStoreKeyring, StaticKeyring

__all__ = [
    "CryptoError",
    "DecryptionError",
    "KeyStoreUnavailableError",
    "Keyring",
    "MalformedEnvelopeError",
    "SecretStoreKeyring",
    "StaticKeyring",
    "UnknownKeyError",
    "UnsupportedVersionError",
    "SealedParts",
    "TokenClaimsError",
    "TokenError",
    "TokenExpiredError",
    "config",
    "decrypt_field",
    "decrypt_parts",
    "encrypt_field",
    "encrypt_parts",
    "jwk",
    "passwords",
    "parse",
    "tenant",
    "tokens",
    "transport",
]
