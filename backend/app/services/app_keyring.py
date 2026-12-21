"""The keyring the application encrypts with: one key from settings (`ENCRYPTION_KEY`, base64url of 32 bytes).

In Azure the setting is a Key Vault reference, so the key is kept in Key Vault and reaches the process as an app
setting. Kirya's `SecretStoreKeyring` replaces this when the secret store is ported (FC2, step 6).
"""

from __future__ import annotations

import base64
from functools import lru_cache

from ..config import get_settings
from ..core import crypto


@lru_cache
def get_keyring() -> crypto.Keyring:
    settings = get_settings()
    if not settings.encryption_key:
        raise crypto.UnknownKeyError("ENCRYPTION_KEY is not set")
    padded = settings.encryption_key + "=" * (-len(settings.encryption_key) % 4)
    material = base64.urlsafe_b64decode(padded)
    return crypto.StaticKeyring({settings.encryption_key_id: material}, settings.encryption_key_id)
