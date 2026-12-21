"""The Google code flow: sealed flow cookie and ID token validation (roadmap FC2 step 2). Google is faked."""

import time
from urllib.parse import parse_qs, urlparse

import pytest

from backend.app.core import crypto
from backend.app.services import google_signin
from backend.app.services.google_signin import GoogleSignInError


@pytest.fixture
def flow(auth_settings):
    return google_signin.start_flow()[0]


def test_google_start_flow_sends_digests_and_pkce_never_the_secrets(auth_settings):
    flow, url = google_signin.start_flow()
    query = {name: values[0] for name, values in parse_qs(urlparse(url).query).items()}
    assert url.startswith(google_signin.AUTHORIZATION_URL)
    assert query["nonce"] == google_signin.digest(flow["nonce"]) and query["code_challenge_method"] == "S256"
    assert flow["code_verifier"] not in url and flow["nonce"] not in url


def test_google_flow_cookie_round_trip_returns_the_flow(flow):
    assert google_signin.open_flow(google_signin.seal_flow(flow), flow["state"]) == flow


@pytest.mark.parametrize("change", ["state", "tampered", "expired", "missing"])
def test_google_flow_cookie_that_cannot_be_trusted_is_refused(flow, change):
    sealed, state = google_signin.seal_flow(flow), flow["state"]
    if change == "state":
        state = "another-state"
    elif change == "tampered":
        sealed = sealed[:-4] + ("AAAA" if not sealed.endswith("AAAA") else "BBBB")
    elif change == "expired":
        sealed = google_signin.seal_flow({**flow, "issued_at": int(time.time()) - google_signin.FLOW_SECONDS - 1})
    else:
        sealed = None
    with pytest.raises(GoogleSignInError):
        google_signin.open_flow(sealed, state)


def test_google_id_token_valid_returns_its_claims(fake_google, flow):
    claims = google_signin.validate_id_token(fake_google.sign(flow), flow)
    assert (claims["sub"], claims["hd"]) == ("1001", "escritorio.test")


@pytest.mark.parametrize("overrides", [
    {"nonce": "another"},
    {"aud": "another-client"},
    {"azp": "another-client"},
    {"iss": "https://evil.test"},
    {"email_verified": False},
    {"hd": None},
    {"exp": 1},
    {"iat": int(time.time()) + 3600},
], ids=["nonce", "audience", "authorized-party", "issuer", "unverified-email", "personal-account", "expired", "future-iat"])
def test_google_id_token_with_a_bad_claim_is_refused(fake_google, flow, overrides):
    with pytest.raises((GoogleSignInError, crypto.TokenError)):
        google_signin.validate_id_token(fake_google.sign(flow, **overrides), flow)


def test_google_id_token_signed_by_another_key_is_refused(fake_google, flow, monkeypatch):
    from cryptography.hazmat.primitives.asymmetric import rsa

    published = fake_google.key
    monkeypatch.setattr(fake_google, "key", rsa.generate_private_key(public_exponent=65537, key_size=2048))
    token = fake_google.sign(flow)
    monkeypatch.setattr(fake_google, "key", published)
    with pytest.raises(crypto.TokenError):
        google_signin.validate_id_token(token, flow)
