"""JWT signing and verification in `backend.app.core.crypto.jwk`: what the sign-in code relies on."""
import base64
import hashlib
import time

import jwt as pyjwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from backend.app.core import crypto
from backend.app.core.crypto import jwk

NOW = int(time.time())  # tokens stay valid for two days so a long test run cannot outlive them
SECRET = "synthetic-secret-synthetic-secret-32"
RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)
RSA_PEM = RSA.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
RSA_PUB = RSA.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
EC = ec.generate_private_key(ec.SECP256R1())
EC_PEM = EC.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
BASE = {"iss": "https://issuer", "aud": "client", "sub": "user-1", "iat": NOW - 5, "nbf": NOW - 5, "exp": NOW + 200000}


def b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def rsa_jwk():
    n = RSA.public_key().public_numbers()
    return {"kty": "RSA", "kid": "k1", "n": b64(n.n.to_bytes((n.n.bit_length() + 7) // 8, "big")),
            "e": b64(n.e.to_bytes((n.e.bit_length() + 7) // 8, "big"))}


def ec_jwk():
    n = EC.public_key().public_numbers()
    return {"kty": "EC", "crv": "P-256", "kid": "e1", "x": b64(n.x.to_bytes(32, "big")), "y": b64(n.y.to_bytes(32, "big"))}


def signed(claims=BASE, key=RSA_PEM, algorithm="RS256", **kw):
    """A token as a federated identity provider would issue it: Andar 42 itself never signs with a public-key algorithm."""
    return pyjwt.encode(claims, key, algorithm=algorithm, **kw)


def refused(**kw):
    with pytest.raises(crypto.TokenError) as raised:
        jwk.verify(kw.pop("token"), kw.pop("key", RSA_PUB), **{"algorithms": ["RS256"], **kw})
    return raised.value


def test_verify_accepts_a_pem_or_a_jwk_key_and_reads_headers():
    token = signed(headers={"kid": "k1", "typ": "logout+jwt"})
    header = jwk.unverified_header(token)
    assert header["kid"] == "k1" and header["typ"] == "logout+jwt" and header["alg"] == "RS256"
    assert jwk.verify(token, RSA_PUB, algorithms=["RS256"], audience="client", issuer="https://issuer")["sub"] == "user-1"
    assert jwk.verify(token, rsa_jwk(), algorithms=["RS256"], audience="client", issuer="https://issuer")["sub"] == "user-1"
    assert jwk.verify(signed(key=EC_PEM, algorithm="ES256"), ec_jwk(), algorithms=["ES256"], audience="client")["aud"] == "client"


def test_hs256_round_trip_and_datetime_claims():
    from datetime import datetime, timedelta, timezone

    token = jwk.sign({"sub": "7", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, SECRET, algorithm="HS256")
    assert jwk.verify(token, SECRET, algorithms=["HS256"])["sub"] == "7"


def test_algorithms_must_be_named_and_the_header_cannot_choose_one():
    with pytest.raises(ValueError):
        jwk.verify(signed(), RSA_PUB, algorithms=[])
    assert refused(token=signed(key=SECRET, algorithm="HS256"), key=RSA_PUB).reason == "token_invalid"  # HS256 against an RS256 allowlist
    assert refused(token=pyjwt.encode(BASE, None, algorithm="none")).reason == "token_invalid"
    assert refused(token="not.a.jwt").reason == "token_invalid"
    assert refused(token=signed(key=SECRET, algorithm="HS256"), key=SECRET).reason == "token_invalid"  # RS256 only allowed: HS256 refused


def test_a_bad_signature_and_a_wrong_key_are_signature_errors():
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_pub = other.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    error = refused(token=signed(), key=other_pub)
    assert error.reason == "signature_invalid" and not isinstance(error, crypto.TokenClaimsError)


@pytest.mark.parametrize("claims, kwargs, reason, kind", [
    ({**BASE, "exp": NOW - 10}, {}, "token_expired", crypto.TokenExpiredError),
    ({**BASE, "nbf": NOW + 100000}, {}, "token_not_yet_valid", crypto.TokenClaimsError),
    ({**BASE, "aud": "other"}, {"audience": "client"}, "audience_mismatch", crypto.TokenClaimsError),
    ({**BASE, "iss": "https://evil"}, {"issuer": "https://issuer"}, "issuer_mismatch", crypto.TokenClaimsError),
    ({k: v for k, v in BASE.items() if k != "aud"}, {"audience": "client"}, "audience_mismatch", crypto.TokenClaimsError),
    ({k: v for k, v in BASE.items() if k != "sub"}, {"require": ["sub"]}, "token_claim_missing", crypto.TokenClaimsError),
    ({k: v for k, v in BASE.items() if k != "exp"}, {"require": ["exp"]}, "token_claim_missing", crypto.TokenClaimsError),
    ({**BASE, "iat": None}, {"audience": "client"}, "token_claim_invalid", crypto.TokenClaimsError),
    ({**BASE, "sub": 7}, {"audience": "client"}, "token_claim_invalid", crypto.TokenClaimsError),
])
def test_refused_claims_carry_a_stable_reason(claims, kwargs, reason, kind):
    error = refused(token=signed(claims), **kwargs)
    assert error.reason == reason and isinstance(error, kind)


def test_a_claims_failure_is_distinguishable_from_a_signature_failure():
    # the key cache refetches on the second kind only (federated_jwks.decode)
    assert issubclass(crypto.TokenExpiredError, crypto.TokenClaimsError) and issubclass(crypto.TokenClaimsError, crypto.TokenError)


def test_options_can_relax_audience_and_expiry_but_not_the_signature():
    old = signed({**BASE, "exp": NOW - 9999, "aud": "whoever"})
    claims = jwk.verify(old, RSA_PUB, algorithms=["RS256"], issuer="https://issuer", verify_aud=False, verify_exp=False)
    assert claims["aud"] == "whoever"
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    assert refused(token=old, key=other, verify_aud=False, verify_exp=False).reason == "signature_invalid"


def test_a_token_issued_a_few_seconds_ahead_is_left_to_the_caller_to_judge():
    assert jwk.verify(signed({**BASE, "iat": NOW + 30}), RSA_PUB, algorithms=["RS256"], audience="client")["iat"] == NOW + 30


def at(token_value):
    return b64(hashlib.sha256(token_value.encode()).digest()[:16])


def test_at_hash_is_checked_when_the_token_carries_it():
    token = signed({**BASE, "at_hash": at("access")})
    assert jwk.verify(token, RSA_PUB, algorithms=["RS256"], audience="client", access_token="access")["at_hash"] == at("access")
    assert refused(token=token, audience="client", access_token="other").reason == "at_hash_invalid"
    assert refused(token=token, audience="client").reason == "at_hash_invalid"  # carries at_hash, no access token given
    assert jwk.verify(signed(), RSA_PUB, algorithms=["RS256"], audience="client", access_token="access")  # no at_hash: accepted, as before
    assert jwk.at_hash("access", "RS256") == at("access")


def test_sign_public_key_algorithm_is_refused():
    for key, algorithm in ((RSA_PEM, "RS256"), (EC_PEM, "ES256"), (SECRET, "NOPE"), (SECRET, "none")):
        with pytest.raises(crypto.TokenError):
            jwk.sign(BASE, key, algorithm=algorithm)
    assert jwk.verify(jwk.sign(BASE, SECRET, algorithm="HS256", headers={"kid": jwk.secret_kid(SECRET)}), SECRET,
                      algorithms=["HS256"], audience="client")["sub"] == "user-1"


def test_errors_never_carry_the_token_or_the_key():
    token = signed()
    error = refused(token=token + "x")
    assert token not in str(error) and RSA_PUB not in str(error) and RSA_PEM not in str(error)
