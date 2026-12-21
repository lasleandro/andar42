"""Versioned envelope of `backend.app.core.crypto` (ported from Kirya Core) and its tenant-bound form."""

import os

import pytest

from backend.app.core import crypto
from backend.app.core.crypto import config as crypto_config

KEY_A = bytes(range(32))
KEY_B = bytes(range(32, 64))


def ring(active="k202612", **extra):
    keys = {"k202612": KEY_A, "k202601": KEY_B}
    keys.update(extra)
    return crypto.StaticKeyring(keys, active)


def seal(plaintext=b"secret", keyring=None, purpose="mfa.seed", context=("user", 7)):
    return crypto.encrypt_field(plaintext, keyring=keyring or ring(), purpose=purpose, context=context)


def test_round_trip_and_format():
    token = seal(b"seed-value")
    version, kid, nonce, _ = crypto.parse(token)
    assert (version, kid, len(nonce)) == ("v1", "k202612", 12)
    assert crypto.decrypt_field(token, keyring=ring(), purpose="mfa.seed", context=("user", 7)) == b"seed-value"


def test_every_encryption_uses_a_fresh_nonce():
    assert seal() != seal()


def test_tampered_ciphertext_fails():
    version, kid, nonce, ciphertext = token_parts(seal())
    flipped = bytes([ciphertext[0] ^ 1]) + ciphertext[1:]
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_field(join(version, kid, nonce, flipped), keyring=ring(), purpose="mfa.seed", context=("user", 7))


def test_tampered_version_or_kid_in_the_text_fails():
    # The kid is part of the authenticated data: pointing a token at another key id never decrypts it.
    token = seal()
    other = ring(k202601=KEY_A)  # same material under another kid: derivation is by key bytes, the AAD still differs
    swapped = token.replace(":k202612:", ":k202601:")
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_field(swapped, keyring=other, purpose="mfa.seed", context=("user", 7))


def test_unknown_kid_fails():
    token = seal()
    only_old = crypto.StaticKeyring({"k202601": KEY_B}, "k202601")
    with pytest.raises(crypto.UnknownKeyError):
        crypto.decrypt_field(token, keyring=only_old, purpose="mfa.seed", context=("user", 7))


def test_another_row_context_fails():
    token = seal(context=("tenant", 1, "user", 7))
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_field(token, keyring=ring(), purpose="mfa.seed", context=("tenant", 2, "user", 7))


def test_another_purpose_fails():
    token = seal(purpose="mfa.seed")
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_field(token, keyring=ring(), purpose="login.flow", context=("user", 7))


def test_context_parts_cannot_be_confused_by_concatenation():
    token = seal(context=("a", "b|c"))
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_field(token, keyring=ring(), purpose="mfa.seed", context=("a|b", "c"))
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_field(token, keyring=ring(), purpose="mfa.seed", context=("a", 1))


def test_old_version_still_decrypts_and_writes_use_the_current_one(monkeypatch):
    monkeypatch.setitem(crypto_config.ALLOWED_VERSIONS, "v0", "A256GCM")
    monkeypatch.setattr(crypto_config, "CURRENT_VERSION", "v0")
    monkeypatch.setattr("backend.app.core.crypto.envelope.CURRENT_VERSION", "v0")
    old = seal(b"written-by-the-old-release")
    assert old.startswith("v0:")
    monkeypatch.setattr(crypto_config, "CURRENT_VERSION", "v1")
    monkeypatch.setattr("backend.app.core.crypto.envelope.CURRENT_VERSION", "v1")
    assert crypto.decrypt_field(old, keyring=ring(), purpose="mfa.seed", context=("user", 7)) == b"written-by-the-old-release"
    assert seal().startswith("v1:")


def test_a_version_no_longer_allowed_is_refused():
    token = seal().replace("v1:", "v9:", 1)
    with pytest.raises(crypto.UnsupportedVersionError):
        crypto.decrypt_field(token, keyring=ring(), purpose="mfa.seed", context=("user", 7))


@pytest.mark.parametrize("text", ["", "v1", "v1:k202612:AAAA", "v1:k202612:AAAA:BBBB:CCCC", "v1:bad kid:AAAAAAAAAAAAAAAA:AAAA",
                                  "v1:k202612:!!!!:AAAA", "v1:k202612:AAAA:AAAA"])
def test_malformed_envelopes_fail_closed(text):
    with pytest.raises(crypto.CryptoError):
        crypto.decrypt_field(text, keyring=ring(), purpose="mfa.seed", context=("user", 7))


def test_non_string_token_fails_closed():
    with pytest.raises(crypto.MalformedEnvelopeError):
        crypto.decrypt_field(None, keyring=ring(), purpose="mfa.seed", context=("user", 7))  # type: ignore[arg-type]


@pytest.mark.parametrize("purpose", ["", "Upper", "has space", "-lead", "x" * 65])
def test_invalid_purpose_is_refused(purpose):
    with pytest.raises(ValueError):
        seal(purpose=purpose)


@pytest.mark.parametrize("context", [(True,), (1.5,), (None,), ([],)])
def test_context_accepts_only_strings_and_integers(context):
    with pytest.raises(ValueError):
        seal(context=context)


def test_key_of_the_wrong_length_is_refused():
    with pytest.raises(crypto.UnknownKeyError):
        crypto.StaticKeyring({"k1": os.urandom(16)}, "k1")


def test_errors_never_carry_the_plaintext_or_the_key():
    token = seal(b"very-secret-plaintext")
    with pytest.raises(crypto.DecryptionError) as raised:
        crypto.decrypt_field(token, keyring=ring(), purpose="login.flow", context=("user", 7))
    text = repr(raised.value) + str(raised.value)
    assert "very-secret-plaintext" not in text and KEY_A.hex() not in text


def test_parts_round_trip_and_match_the_text_form():
    parts = crypto.encrypt_parts(b"payload", keyring=ring(), purpose="password.email", context=("user", 7, "job-1"))
    assert (parts.version, parts.kid, len(parts.nonce)) == ("v1", "k202612", 12)
    assert crypto.decrypt_parts(*parts, keyring=ring(), purpose="password.email", context=("user", 7, "job-1")) == b"payload"
    token = ":".join([parts.version, parts.kid, crypto.envelope._b64(parts.nonce), crypto.envelope._b64(parts.ciphertext)])
    assert crypto.decrypt_field(token, keyring=ring(), purpose="password.email", context=("user", 7, "job-1")) == b"payload"


def test_parts_refuse_a_changed_context_purpose_or_piece():
    parts = crypto.encrypt_parts(b"payload", keyring=ring(), purpose="password.email", context=("user", 7))
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_parts(*parts, keyring=ring(), purpose="password.email", context=("user", 8))
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt_parts(*parts, keyring=ring(), purpose="login.flow", context=("user", 7))
    with pytest.raises(crypto.UnsupportedVersionError):
        crypto.decrypt_parts("v9", *parts[1:], keyring=ring(), purpose="password.email", context=("user", 7))
    with pytest.raises(crypto.MalformedEnvelopeError):
        crypto.decrypt_parts(parts.version, parts.kid, parts.nonce[:8], parts.ciphertext, keyring=ring(),
                             purpose="password.email", context=("user", 7))
    with pytest.raises(crypto.MalformedEnvelopeError):
        crypto.decrypt_parts(parts.version, "bad kid", parts.nonce, parts.ciphertext, keyring=ring(),
                             purpose="password.email", context=("user", 7))
    with pytest.raises(crypto.MalformedEnvelopeError):
        crypto.decrypt_parts(parts.version, parts.kid, parts.nonce, None, keyring=ring(),  # type: ignore[arg-type]
                             purpose="password.email", context=("user", 7))


def token_parts(token):
    return crypto.parse(token)


def join(version, kid, nonce, ciphertext):
    return ":".join([version, kid, crypto.envelope._b64(nonce), crypto.envelope._b64(ciphertext)])


def test_tenant_envelope_another_tenant_fails():
    token = crypto.tenant.encrypt_for_tenant(b"gemini-key", keyring=ring(), purpose="llm.credential", tenant_id=1, context=("credential", 5))
    assert crypto.tenant.decrypt_for_tenant(token, keyring=ring(), purpose="llm.credential", tenant_id=1, context=("credential", 5)) == b"gemini-key"
    with pytest.raises(crypto.DecryptionError):
        crypto.tenant.decrypt_for_tenant(token, keyring=ring(), purpose="llm.credential", tenant_id=2, context=("credential", 5))
    with pytest.raises(crypto.DecryptionError):
        crypto.tenant.decrypt_for_tenant(token, keyring=ring(), purpose="llm.credential", tenant_id=1, context=("credential", 6))
