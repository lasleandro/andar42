"""Backend-only secret storage: an encrypted local file for development, Azure Key Vault elsewhere.

Ported from Kirya Core's `connector_secrets.py`. The domain stores only a reference (`SecretReference`: tenant,
purpose, provider, binding); the value lives here and is resolved by backend code only. Cut from Kirya: the Fernet
shape of the local file and the moves between shapes (Andar 42 never wrote Fernet), and the reference-file switch.
"""

from __future__ import annotations

import fcntl
import json
import os
import secrets
import tempfile
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

from ..config import get_settings
from ..core import crypto

#: Purpose and context of the local store file in the versioned envelope.
STORE_PURPOSE = "secret.store"
STORE_CONTEXT = ("store",)


class SecretStoreError(RuntimeError):
    """A secret cannot be safely stored or resolved. The message never carries the value."""


@dataclass(frozen=True)
class SecretBinding:
    """Opaque server-only reference to one secret value."""

    provider: str
    binding_id: str


class SecretStore(Protocol):
    provider: str

    def put(self, value: str) -> SecretBinding:
        """Persist a value and return an opaque binding."""

    def resolve(self, binding: SecretBinding) -> str:
        """Resolve a value for backend use only."""

    def delete(self, binding: SecretBinding) -> None:
        """Remove a stored value."""


class LocalEncryptedSecretStore:
    """Encrypted, file-backed development store. It has no list operation: the references live in PostgreSQL;
    this file only maps opaque binding ids to values, sealed as one envelope."""

    provider = "local_encrypted"

    def __init__(self, path: str | Path, keyring: crypto.Keyring) -> None:
        self._path = Path(path)
        self._keyring = keyring

    def put(self, value: str) -> SecretBinding:
        if not value:
            raise SecretStoreError("Secret value is required")
        with self._lock(exclusive=True):
            entries = self._load()
            binding = SecretBinding(self.provider, secrets.token_urlsafe(24))
            entries[binding.binding_id] = value
            self._save(entries)
        return binding

    def resolve(self, binding: SecretBinding) -> str:
        self._require_provider(binding)
        with self._lock(exclusive=False):
            value = self._load().get(binding.binding_id)
        if value is None:
            raise SecretStoreError("Secret is unavailable")
        return value

    def delete(self, binding: SecretBinding) -> None:
        self._require_provider(binding)
        with self._lock(exclusive=True):
            entries = self._load()
            if binding.binding_id in entries:
                del entries[binding.binding_id]
                self._save(entries)

    def _require_provider(self, binding: SecretBinding) -> None:
        if binding.provider != self.provider:
            raise SecretStoreError("Secret provider mismatch")

    @contextmanager
    def _lock(self, *, exclusive: bool):
        """Serialize read-modify-write cycles across workers and processes."""
        self._path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(self._path.with_name(f"{self._path.name}.lock"), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
            yield
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def _load(self) -> dict[str, str]:
        if not self._path.exists():
            return {}
        try:
            plaintext = crypto.decrypt_field(self._path.read_text("ascii"), keyring=self._keyring, purpose=STORE_PURPOSE,
                                             context=STORE_CONTEXT)
            entries = json.loads(plaintext)
        except (OSError, ValueError, crypto.CryptoError) as exc:
            raise SecretStoreError("Local secret store cannot be read") from exc
        if not isinstance(entries, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in entries.items()):
            raise SecretStoreError("Local secret store has invalid content")
        return entries

    def _save(self, entries: dict[str, str]) -> None:
        data = json.dumps(entries, separators=(",", ":")).encode()
        sealed = crypto.encrypt_field(data, keyring=self._keyring, purpose=STORE_PURPOSE, context=STORE_CONTEXT)
        descriptor, temporary_path = tempfile.mkstemp(prefix=".secrets-", dir=self._path.parent)
        try:
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "w", encoding="ascii") as handle:
                handle.write(sealed)
            os.replace(temporary_path, self._path)
        except OSError as exc:
            Path(temporary_path).unlink(missing_ok=True)
            raise SecretStoreError("Local secret store cannot be written") from exc


class AzureKeyVaultSecretStore:
    """Key Vault store. A binding is the vault secret's own name. `credential` is any Azure `TokenCredential`, so
    tests inject a fake one."""

    provider = "azure_key_vault"
    _NAME_PREFIX = "andar42-secret-"

    def __init__(self, vault_uri: str, credential) -> None:
        if not vault_uri:
            raise SecretStoreError("Azure Key Vault URI is not configured")
        from azure.core.exceptions import AzureError
        from azure.keyvault.secrets import SecretClient

        self._AzureError = AzureError
        self._client = SecretClient(vault_url=vault_uri, credential=credential)

    def put(self, value: str) -> SecretBinding:
        if not value:
            raise SecretStoreError("Secret value is required")
        name = f"{self._NAME_PREFIX}{uuid.uuid4().hex}"
        try:
            self._client.set_secret(name, value)
        except self._AzureError as exc:
            raise SecretStoreError("Azure Key Vault write failed") from exc
        return SecretBinding(self.provider, name)

    def resolve(self, binding: SecretBinding) -> str:
        self._require_provider(binding)
        try:
            return self._client.get_secret(binding.binding_id).value
        except self._AzureError as exc:
            raise SecretStoreError("Secret is unavailable") from exc

    def delete(self, binding: SecretBinding) -> None:
        self._require_provider(binding)
        try:
            self._client.begin_delete_secret(binding.binding_id).result()
        except self._AzureError as exc:
            raise SecretStoreError("Azure Key Vault delete failed") from exc

    def _require_provider(self, binding: SecretBinding) -> None:
        if binding.provider != self.provider:
            raise SecretStoreError("Secret provider mismatch")


def _build_local_encrypted_store() -> SecretStore:
    from .app_keyring import get_keyring

    return LocalEncryptedSecretStore(get_settings().local_secret_store_file, get_keyring())


def _build_azure_key_vault_store() -> SecretStore:
    from azure.identity import DefaultAzureCredential

    settings = get_settings()
    credential = DefaultAzureCredential(managed_identity_client_id=settings.azure_key_vault_managed_identity_client_id or None)
    return AzureKeyVaultSecretStore(settings.azure_key_vault_uri, credential)


#: A new backend registers a factory here; `get_secret_store` does not change.
_SECRET_STORE_FACTORIES: dict[str, Callable[[], SecretStore]] = {
    LocalEncryptedSecretStore.provider: _build_local_encrypted_store,
    AzureKeyVaultSecretStore.provider: _build_azure_key_vault_store,
}


def get_secret_store() -> SecretStore:
    """The configured store (`SECRET_STORE_PROVIDER`)."""
    factory = _SECRET_STORE_FACTORIES.get(get_settings().secret_store_provider)
    if factory is None:
        raise SecretStoreError("Configured secret store provider is unavailable")
    return factory()
