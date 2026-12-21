"""Errors of the crypto module. Messages never carry plaintext, ciphertext, keys or key material (R7)."""

from __future__ import annotations


class CryptoError(Exception):
    """Base class: callers that only need to fail closed catch this."""


class MalformedEnvelopeError(CryptoError):
    """The stored text is not a `vN:kid:nonce:ct` envelope."""


class UnsupportedVersionError(CryptoError):
    """The envelope version is not in `ALLOWED_VERSIONS`."""


class UnknownKeyError(CryptoError):
    """The key id is not known to the key store, or its material is unusable."""


class KeyStoreUnavailableError(CryptoError):
    """The key reference or the key store cannot be read right now."""


class DecryptionError(CryptoError):
    """Authentication failed: tampered ciphertext, wrong key, or a different purpose or context."""
