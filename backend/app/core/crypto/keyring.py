"""Resolves a key id (`kid`) to 256-bit key material (CRYPTOGRAPHY-PQC.md 3.4).

Custody is not reinvented here. The production and development key stores already exist as `SecretStore`
providers (`local_encrypted` for development, `azure_key_vault` where Key Vault is configured), and the key
reference file `mfa-key-reference.json` already maps a `kid` to a binding in that store. `SecretStoreKeyring`
reads the same reference format, so one key custody serves the MFA path and this module (decision K-D5).

A key resolved from the store is cached for a short time so a Key Vault round trip is not paid per field.
"""

from __future__ import annotations

import base64
import json
import time
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Protocol

from .config import KEY_BYTES, KEY_CACHE_TTL_SECONDS, KEY_REFERENCE_VERSION, KID_PATTERN
from .errors import KeyStoreUnavailableError, UnknownKeyError

if TYPE_CHECKING:  # the secret store imports this package, so the import is deferred where it is used
    from backend.app.services.connector_secrets import SecretStore


class Keyring(Protocol):
    """What the envelope needs from a key store."""

    def active_kid(self) -> str:
        """The `kid` new encryptions use."""

    def key(self, kid: str) -> bytes:
        """The 256-bit master key of `kid`. Raises `UnknownKeyError` when it is not available."""


def _checked_key(material: bytes) -> bytes:
    if len(material) != KEY_BYTES:
        raise UnknownKeyError("key material has the wrong length")
    return material


class StaticKeyring:
    """In-memory keys, for tests and for tools that already hold the key. Not a production key store."""

    def __init__(self, keys: dict[str, bytes], active: str) -> None:
        for kid, material in keys.items():
            if not KID_PATTERN.fullmatch(kid):
                raise ValueError("invalid kid")
            _checked_key(material)
        if active not in keys:
            raise ValueError("the active kid has no key")
        self._keys = dict(keys)
        self._active = active

    def active_kid(self) -> str:
        return self._active

    def key(self, kid: str) -> bytes:
        try:
            return self._keys[kid]
        except KeyError:
            raise UnknownKeyError("unknown kid") from None


class SecretStoreKeyring:
    """Keys kept in a `SecretStore`, found through a key reference file.

    File format (the one `var/mfa-key-reference.json` has): `{"version": 1, "provider": "<store provider>",
    "active_key_id": "<kid>", "keys": {"<kid>": "<binding id>"}}`. The secret behind a binding is the base64
    (URL-safe) text of 32 random bytes.
    """

    def __init__(self, reference_path: str | Path, store: SecretStore, *, ttl_seconds: float = KEY_CACHE_TTL_SECONDS,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._path = Path(reference_path)
        self._store = store
        self._ttl = ttl_seconds
        self._clock = clock
        self._metadata: tuple[float, str, dict[str, str]] | None = None
        self._keys: dict[str, tuple[float, bytes]] = {}

    def _reference(self) -> tuple[str, dict[str, str]]:
        now = self._clock()
        if self._metadata is not None and now - self._metadata[0] < self._ttl:
            return self._metadata[1], self._metadata[2]
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if type(data["version"]) is not int or data["version"] != KEY_REFERENCE_VERSION:
                raise ValueError("version")
            if data["provider"] != self._store.provider:
                raise ValueError("provider")
            active, keys = data["active_key_id"], data["keys"]
            if not isinstance(keys, dict) or active not in keys:
                raise ValueError("keys")
            for kid, binding_id in keys.items():
                # Any non-empty id, as the reference file always allowed: ids written before the envelope keep resolving.
                # Only an id that goes into an envelope must fit its format (checked in `encrypt_parts`).
                if not isinstance(kid, str) or not kid or not isinstance(binding_id, str) or not binding_id:
                    raise ValueError("entry")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise KeyStoreUnavailableError("key reference is unavailable") from exc
        self._metadata = (now, active, dict(keys))
        return active, self._metadata[2]

    def active_kid(self) -> str:
        return self._reference()[0]

    def key(self, kid: str) -> bytes:
        from backend.app.services.connector_secrets import SecretBinding, SecretStoreError  # deferred: see the top of the module

        now = self._clock()
        cached = self._keys.get(kid)
        if cached is not None and now - cached[0] < self._ttl:
            return cached[1]
        binding_id = self._reference()[1].get(kid)
        if binding_id is None:
            raise UnknownKeyError("unknown kid")
        try:
            text = self._store.resolve(SecretBinding(provider=self._store.provider, binding_id=binding_id))
        except (SecretStoreError, OSError) as exc:  # the local store locks a file: a read-only or unreadable disk is "unavailable" too
            raise KeyStoreUnavailableError("key store is unavailable") from exc
        try:
            material = base64.b64decode(text.encode("ascii"), altchars=b"-_", validate=True)
        except (ValueError, UnicodeEncodeError) as exc:
            raise UnknownKeyError("key material is not valid") from exc
        material = _checked_key(material)
        self._keys[kid] = (now, material)
        return material
