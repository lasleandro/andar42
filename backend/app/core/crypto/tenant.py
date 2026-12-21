"""The envelope bound to one tenant (rule 4 of docs/CRYPTO_INVENTORY_2026-12-21.md).

Every encrypted field of tenant data goes through these two functions, so the tenant is always part of the
authenticated context: a value copied to another tenant, another row or another purpose does not decrypt.
"""

from __future__ import annotations

from typing import Sequence

from .envelope import decrypt_field, encrypt_field
from .keyring import Keyring


def encrypt_for_tenant(plaintext: bytes, *, keyring: Keyring, purpose: str, tenant_id: int,
                       context: Sequence[str | int] = ()) -> str:
    """The envelope of ``plaintext`` for ``purpose``, bound to ``tenant_id`` and the caller's row ``context``."""
    return encrypt_field(plaintext, keyring=keyring, purpose=purpose, context=("tenant", tenant_id, *context))


def decrypt_for_tenant(token: str, *, keyring: Keyring, purpose: str, tenant_id: int,
                       context: Sequence[str | int] = ()) -> bytes:
    """The plaintext of an envelope written by `encrypt_for_tenant` with the same tenant, purpose and context."""
    return decrypt_field(token, keyring=keyring, purpose=purpose, context=("tenant", tenant_id, *context))
