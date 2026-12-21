"""Key resolution of `backend.app.core.crypto` through the real local encrypted secret store (ported from Kirya Core)."""

import base64
import json
import os

import pytest

from backend.app.core import crypto
from backend.app.services.connector_secrets import LocalEncryptedSecretStore


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def b64(material: bytes) -> str:
    return base64.urlsafe_b64encode(material).decode()


@pytest.fixture
def store(tmp_path):
    return LocalEncryptedSecretStore(tmp_path / "secrets.enc", crypto.StaticKeyring({"s1": os.urandom(32)}, "s1"))


def write_reference(path, store, active, kids, provider=None, version=1):
    path.write_text(json.dumps({"version": version, "provider": provider or store.provider, "active_key_id": active, "keys": kids}))


def test_keyring_resolves_the_active_key_and_encrypts_through_the_store(tmp_path, store):
    material = os.urandom(32)
    binding = store.put(b64(material))
    reference = tmp_path / "ref.json"
    write_reference(reference, store, "k1", {"k1": binding.binding_id})
    ring = crypto.SecretStoreKeyring(reference, store)
    assert ring.active_kid() == "k1" and ring.key("k1") == material
    token = crypto.encrypt_field(b"hello", keyring=ring, purpose="test.field", context=(1,))
    assert crypto.decrypt_field(token, keyring=ring, purpose="test.field", context=(1,)) == b"hello"


def test_keyring_old_key_decrypts_after_rotation(tmp_path, store):
    old, new = os.urandom(32), os.urandom(32)
    old_binding, new_binding = store.put(b64(old)), store.put(b64(new))
    reference = tmp_path / "ref.json"
    write_reference(reference, store, "k1", {"k1": old_binding.binding_id})
    before = crypto.encrypt_field(b"x", keyring=crypto.SecretStoreKeyring(reference, store), purpose="test.field", context=(1,))
    write_reference(reference, store, "k2", {"k1": old_binding.binding_id, "k2": new_binding.binding_id})
    rotated = crypto.SecretStoreKeyring(reference, store)
    assert rotated.active_kid() == "k2"
    assert crypto.decrypt_field(before, keyring=rotated, purpose="test.field", context=(1,)) == b"x"
    assert crypto.parse(crypto.encrypt_field(b"y", keyring=rotated, purpose="test.field", context=(1,)))[1] == "k2"


def test_keyring_key_is_cached_until_the_ttl_then_read_again(tmp_path, store):
    binding = store.put(b64(os.urandom(32)))
    reference = tmp_path / "ref.json"
    write_reference(reference, store, "k1", {"k1": binding.binding_id})
    clock = Clock()
    ring = crypto.SecretStoreKeyring(reference, store, ttl_seconds=60, clock=clock)
    first = ring.key("k1")
    store.delete(binding)
    clock.now += 59
    assert ring.key("k1") == first  # served from memory
    clock.now += 2
    with pytest.raises(crypto.KeyStoreUnavailableError):
        ring.key("k1")  # the store no longer has it


def test_keyring_unknown_kid_and_bad_material_fail(tmp_path, store):
    short = store.put(b64(os.urandom(16)))
    garbage = store.put("not base64 !!")
    reference = tmp_path / "ref.json"
    write_reference(reference, store, "k1", {"k1": short.binding_id, "k2": garbage.binding_id})
    ring = crypto.SecretStoreKeyring(reference, store)
    with pytest.raises(crypto.UnknownKeyError):
        ring.key("missing")
    with pytest.raises(crypto.UnknownKeyError):
        ring.key("k1")
    with pytest.raises(crypto.UnknownKeyError):
        ring.key("k2")


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(version=2),
    lambda d: d.update(provider="azure_key_vault"),
    lambda d: d.update(active_key_id="absent"),
    lambda d: d.update(keys={"k1": "binding", "": "b"}),
    lambda d: d.update(keys={"k1": ""}),
    lambda d: d.pop("keys"),
])
def test_keyring_invalid_reference_fails_closed(tmp_path, store, mutate):
    data = {"version": 1, "provider": store.provider, "active_key_id": "k1", "keys": {"k1": "binding"}}
    mutate(data)
    reference = tmp_path / "ref.json"
    reference.write_text(json.dumps(data))
    with pytest.raises(crypto.KeyStoreUnavailableError):
        crypto.SecretStoreKeyring(reference, store).active_kid()


def test_keyring_missing_reference_file_fails_closed(tmp_path, store):
    with pytest.raises(crypto.KeyStoreUnavailableError):
        crypto.SecretStoreKeyring(tmp_path / "absent.json", store).active_kid()


@pytest.mark.parametrize("error", [PermissionError("denied"), OSError(30, "read-only file system")])
def test_keyring_a_disk_failure_while_reading_the_key_is_unavailable_not_a_crash(tmp_path, store, monkeypatch, error):
    # the local store takes a lock file before it reads; a caller answers 503 (not 500) only for KeyStoreUnavailableError
    binding = store.put(b64(os.urandom(32)))
    reference = tmp_path / "ref.json"
    write_reference(reference, store, "k1", {"k1": binding.binding_id})

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(store, "_lock", fail)
    with pytest.raises(crypto.KeyStoreUnavailableError):
        crypto.SecretStoreKeyring(reference, store).key("k1")
