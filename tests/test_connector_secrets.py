"""The secret store (ported from Kirya Core's `test_connector_secrets.py`; credential metadata cases come with their
own service). Azure Key Vault is faked."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from backend.app.config import Settings, get_settings
from backend.app.core import crypto
from backend.app.services.connector_secrets import (
    AzureKeyVaultSecretStore,
    LocalEncryptedSecretStore,
    SecretBinding,
    SecretStoreError,
    get_secret_store,
)


def _local(path) -> LocalEncryptedSecretStore:
    return LocalEncryptedSecretStore(path, crypto.StaticKeyring({"s1": os.urandom(32)}, "s1"))


def test_local_secret_store_resolves_value_from_opaque_binding(tmp_path):
    store = _local(tmp_path / "secrets.enc")
    binding = store.put("canary-secret")
    assert binding.provider == "local_encrypted" and store.resolve(binding) == "canary-secret"
    assert "canary-secret" not in (tmp_path / "secrets.enc").read_text()


def test_local_secret_store_deleted_binding_no_longer_resolves(tmp_path):
    store = _local(tmp_path / "secrets.enc")
    binding = store.put("canary-secret")
    store.delete(binding)
    with pytest.raises(SecretStoreError):
        store.resolve(binding)


def test_local_secret_store_preserves_concurrent_writes(tmp_path):
    store = _local(tmp_path / "secrets.enc")
    values = [f"concurrent-secret-{index}" for index in range(32)]
    with ThreadPoolExecutor(max_workers=8) as executor:
        bindings = list(executor.map(store.put, values))
    assert [store.resolve(binding) for binding in bindings] == values


def test_local_secret_store_rejects_provider_mismatch(tmp_path):
    with pytest.raises(SecretStoreError):
        _local(tmp_path / "secrets.enc").resolve(SecretBinding("azure_key_vault", "other"))


def test_local_secret_store_cannot_be_read_with_another_master_key(tmp_path):
    binding = _local(tmp_path / "secrets.enc").put("wrong-key-canary")
    with pytest.raises(SecretStoreError):
        _local(tmp_path / "secrets.enc").resolve(binding)


def test_local_secret_store_directory_is_excluded_from_git_and_images():
    root = Path(__file__).resolve().parents[1]
    assert ".secrets/" in (root / ".gitignore").read_text().splitlines()
    assert not any(line.strip().lstrip("!").startswith(".secrets") for line in (root / ".dockerignore").read_text().splitlines())


def test_default_secret_store_location_is_independent_of_working_directory(tmp_path, monkeypatch):
    original = Settings(_env_file=None, pg_local_user="u", pg_local_password="p").local_secret_store_file
    monkeypatch.chdir(tmp_path)
    assert original.is_absolute()
    assert Settings(_env_file=None, pg_local_user="u", pg_local_password="p").local_secret_store_file == original


class _FakeAzureError(Exception):
    pass


class _FakeSecret:
    def __init__(self, value: str) -> None:
        self.value = value


class _FakePoller:
    def result(self):
        return None


class _FakeSecretClient:
    def __init__(self, vault_url: str, credential) -> None:
        self.secrets: dict[str, str] = {}

    def set_secret(self, name, value):
        self.secrets[name] = value

    def get_secret(self, name):
        if name not in self.secrets:
            raise _FakeAzureError("not found")
        return _FakeSecret(self.secrets[name])

    def begin_delete_secret(self, name):
        self.secrets.pop(name, None)
        return _FakePoller()


@pytest.fixture
def fake_azure(monkeypatch):
    import azure.core.exceptions
    import azure.identity
    import azure.keyvault.secrets

    monkeypatch.setattr(azure.keyvault.secrets, "SecretClient", _FakeSecretClient)
    monkeypatch.setattr(azure.core.exceptions, "AzureError", _FakeAzureError)
    monkeypatch.setattr(azure.identity, "DefaultAzureCredential", lambda **kwargs: object())


def test_azure_key_vault_store_round_trips_then_deletes_a_value(fake_azure):
    store = AzureKeyVaultSecretStore("https://example.vault.azure.net/", credential=object())
    binding = store.put("azure-canary-secret")
    assert binding.provider == "azure_key_vault" and binding.binding_id.startswith("andar42-secret-")
    assert store.resolve(binding) == "azure-canary-secret"
    store.delete(binding)
    with pytest.raises(SecretStoreError):
        store.resolve(binding)


def test_azure_key_vault_store_rejects_provider_mismatch_and_a_missing_uri(fake_azure):
    with pytest.raises(SecretStoreError):
        AzureKeyVaultSecretStore("https://example.vault.azure.net/", credential=object()).resolve(SecretBinding("local_encrypted", "x"))
    with pytest.raises(SecretStoreError):
        AzureKeyVaultSecretStore("", credential=object())


@pytest.mark.parametrize("provider, expected", [
    ("local_encrypted", LocalEncryptedSecretStore),
    ("azure_key_vault", AzureKeyVaultSecretStore),
    ("unknown_provider", None),
])
def test_secret_store_registry_selects_by_configured_provider(auth_settings, fake_azure, monkeypatch, tmp_path, provider,
                                                              expected):
    monkeypatch.setenv("SECRET_STORE_PROVIDER", provider)
    monkeypatch.setenv("LOCAL_SECRET_STORE_PATH", str(tmp_path / "secrets.enc"))
    monkeypatch.setenv("AZURE_KEY_VAULT_URI", "https://example.vault.azure.net/")
    get_settings.cache_clear()
    if expected is None:
        with pytest.raises(SecretStoreError):
            get_secret_store()
    else:
        assert isinstance(get_secret_store(), expected)
