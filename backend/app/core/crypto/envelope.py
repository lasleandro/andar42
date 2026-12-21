"""Versioned encrypted value: `vN:kid:nonce:ciphertext` (CRYPTOGRAPHY-PQC.md 3.2, rule R4).

AES-256-GCM. The data key is not the stored master key itself: it is derived from it with HKDF-SHA-256 for one
`purpose`, so a key that protects MFA seeds never encrypts login flows (guide 3.4). The authenticated data binds
the version, the `kid`, the purpose and a caller-chosen `context`, so a ciphertext copied to another row, another
purpose or another tenant fails to decrypt instead of returning someone else's data.

The context is a sequence the caller builds from what identifies the row, for example
`("mfa", user_id)` or `("login.flow", transaction_id)`; add the tenant id when the row has one (decision K-D4).
"""

from __future__ import annotations

import base64
import json
import os
from typing import NamedTuple, Sequence

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .config import ALLOWED_VERSIONS, CURRENT_VERSION, HKDF_INFO_PREFIX, KEY_BYTES, KID_PATTERN, NONCE_BYTES, PURPOSE_PATTERN
from .errors import DecryptionError, MalformedEnvelopeError, UnknownKeyError, UnsupportedVersionError
from .keyring import Keyring

Context = Sequence[str | int]


class SealedParts(NamedTuple):
    """The four pieces of an envelope, for rows that keep them in separate columns instead of one text."""

    version: str
    kid: str
    nonce: bytes
    ciphertext: bytes


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    try:
        return base64.b64decode((text + "=" * (-len(text) % 4)).encode("ascii"), altchars=b"-_", validate=True)
    except (ValueError, UnicodeEncodeError):
        raise MalformedEnvelopeError("malformed envelope") from None


def _check_purpose(purpose: str) -> None:
    if not PURPOSE_PATTERN.fullmatch(purpose):
        raise ValueError("invalid purpose")


def _aad(version: str, kid: str, purpose: str, context: Context) -> bytes:
    for part in context:
        if isinstance(part, bool) or not isinstance(part, (str, int)):
            raise ValueError("context parts are strings or integers")
    return json.dumps(["andar42", version, kid, purpose, list(context)], separators=(",", ":")).encode("utf-8")


def _data_key(master: bytes, purpose: str, version: str) -> bytes:
    info = b"|".join([HKDF_INFO_PREFIX, purpose.encode("ascii"), version.encode("ascii")])
    return HKDF(algorithm=hashes.SHA256(), length=KEY_BYTES, salt=None, info=info).derive(master)


def encrypt_parts(plaintext: bytes, *, keyring: Keyring, purpose: str, context: Context) -> SealedParts:
    """Encrypt with the active key and the current version, returning the pieces."""
    _check_purpose(purpose)
    kid = keyring.active_kid()
    if not KID_PATTERN.fullmatch(kid):  # the id is written into the text: letters, digits, `_` and `-` only
        raise UnknownKeyError("the active key id cannot be written into an envelope")
    nonce = os.urandom(NONCE_BYTES)
    key = _data_key(keyring.key(kid), purpose, CURRENT_VERSION)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, _aad(CURRENT_VERSION, kid, purpose, context))
    return SealedParts(CURRENT_VERSION, kid, nonce, ciphertext)


def encrypt_field(plaintext: bytes, *, keyring: Keyring, purpose: str, context: Context) -> str:
    """Encrypt with the active key and the current version, as one `vN:kid:nonce:ct` text."""
    parts = encrypt_parts(plaintext, keyring=keyring, purpose=purpose, context=context)
    return f"{parts.version}:{parts.kid}:{_b64(parts.nonce)}:{_b64(parts.ciphertext)}"


def parse(token: str) -> tuple[str, str, bytes, bytes]:
    """Split an envelope into version, `kid`, nonce and ciphertext, checking only its shape."""
    parts = token.split(":") if isinstance(token, str) else []
    if len(parts) != 4:
        raise MalformedEnvelopeError("malformed envelope")
    version, kid, nonce_text, ciphertext_text = parts
    if version not in ALLOWED_VERSIONS:
        raise UnsupportedVersionError("unsupported envelope version")
    if not KID_PATTERN.fullmatch(kid):
        raise MalformedEnvelopeError("malformed envelope")
    nonce = _unb64(nonce_text)
    if len(nonce) != NONCE_BYTES:
        raise MalformedEnvelopeError("malformed envelope")
    return version, kid, nonce, _unb64(ciphertext_text)


def decrypt_parts(version: str, kid: str, nonce: bytes, ciphertext: bytes, *, keyring: Keyring, purpose: str,
                  context: Context) -> bytes:
    """Authenticate and decrypt the pieces of any allowed version. Fails closed: never returns partial data."""
    _check_purpose(purpose)
    if version not in ALLOWED_VERSIONS:
        raise UnsupportedVersionError("unsupported envelope version")
    if (not isinstance(kid, str) or not KID_PATTERN.fullmatch(kid) or not isinstance(nonce, bytes)
            or len(nonce) != NONCE_BYTES or not isinstance(ciphertext, bytes)):
        raise MalformedEnvelopeError("malformed envelope")
    key = _data_key(keyring.key(kid), purpose, version)
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, _aad(version, kid, purpose, context))
    except InvalidTag:
        raise DecryptionError("decryption failed") from None


def decrypt_field(token: str, *, keyring: Keyring, purpose: str, context: Context) -> bytes:
    """Authenticate and decrypt any allowed version of a `vN:kid:nonce:ct` text. Fails closed."""
    version, kid, nonce, ciphertext = parse(token)
    return decrypt_parts(version, kid, nonce, ciphertext, keyring=keyring, purpose=purpose, context=context)
