"""Keyed digests and password hashing of the central module (ported from Kirya Core)."""

import hashlib
import hmac

from backend.app.core.crypto import passwords, tokens


def test_hmac_and_derived_key_shapes():
    key = hashlib.sha256(b"label:secret").digest()
    assert tokens.derive_key("label", "secret") == key
    assert tokens.hmac_sha256(key, b"m") == hmac.new(key, b"m", hashlib.sha256).digest()
    assert tokens.hmac_sha256_hex(key, b"m") == hmac.new(key, b"m", hashlib.sha256).hexdigest()


def test_equal_never_raises_on_hostile_input_and_does_not_mix_kinds():
    assert tokens.equal("abc", "abc") and tokens.equal(b"abc", b"abc")
    assert not tokens.equal("abc", "abd")
    assert not tokens.equal("é", "e")  # hmac.compare_digest raises TypeError on non-ASCII text
    assert tokens.equal("é", "é")
    assert not tokens.equal("abc", b"abc")


def test_password_hash_verifies_and_garbage_hash_is_a_refusal_not_an_error():
    hashed = passwords.hash_password("correct horse")
    assert passwords.verify_password("correct horse", hashed)
    assert not passwords.verify_password("wrong", hashed)
    for bad in (None, "", "not-a-bcrypt-hash", "$2b$12$short"):
        assert passwords.verify_password("x", bad) is False


def test_content_digest_ignores_key_order_and_sees_one_changed_character():
    assert tokens.content_digest({"a": 1, "b": "ofício"}) == tokens.content_digest({"b": "ofício", "a": 1})
    assert tokens.content_digest({"a": 1, "b": "ofício"}) != tokens.content_digest({"a": 1, "b": "ofícios"})
    assert len(tokens.content_digest([])) == 64
