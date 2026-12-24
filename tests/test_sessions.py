"""Session tokens: what they carry, which ones are refused, and key rotation (roadmap FC2 step 2)."""

import pytest

from backend.app.config import get_settings
from backend.app.core import crypto
from backend.app.services import sessions


def test_sessions_access_token_round_trip_carries_person_tenant_and_version(auth_settings):
    claims = sessions.verify_token(sessions.create_access_token(7, 3, 2), "access")
    assert (claims["sub"], claims["tid"], claims["session_version"]) == ("7", 3, 2)


def test_sessions_sign_in_time_is_carried_and_a_token_without_it_counts_as_long_ago(auth_settings):
    """Roadmap CA2: `auth_time` is the sign-in's, kept on refresh; tokens issued before it was kept have none."""
    kept = sessions.verify_token(sessions.create_refresh_token(7, 3, 0, auth_time=1_700_000_000), "refresh")
    old = crypto.jwk.sign({"sub": "7", "tid": 3, "session_version": 0, "type": "access", "exp": 4102444800},
                          sessions._secrets()[0], algorithm="HS256",
                          headers={"kid": crypto.jwk.secret_kid(sessions._secrets()[0])})
    assert sessions.signed_in_at(kept) == 1_700_000_000
    assert sessions.signed_in_at(sessions.verify_token(old, "access")) == 0


def test_sessions_refresh_token_is_not_an_access_token(auth_settings):
    assert sessions.verify_token(sessions.create_refresh_token(7, 3, 0), "access") is None


@pytest.mark.parametrize("token", ["", "not-a-token", "a.b.c"])
def test_sessions_malformed_token_is_refused_without_raising(auth_settings, token):
    assert sessions.verify_token(token, "access") is None


def test_sessions_token_of_an_unknown_key_is_refused(auth_settings):
    foreign = crypto.jwk.sign({"sub": "7", "tid": 3, "session_version": 0, "type": "access", "exp": 4102444800},
                              "f" * 48, algorithm="HS256", headers={"kid": crypto.jwk.secret_kid("f" * 48)})
    assert sessions.verify_token(foreign, "access") is None


def test_sessions_token_of_the_previous_key_is_accepted_during_rotation(auth_settings, monkeypatch):
    old = sessions.create_access_token(7, 3, 0)
    monkeypatch.setenv("JWT_PREVIOUS_SECRET_KEY", "s" * 48)
    monkeypatch.setenv("JWT_SECRET_KEY", "n" * 48)
    get_settings.cache_clear()
    sessions._secrets.cache_clear()
    assert sessions.verify_token(old, "access")["sub"] == "7"
    assert sessions.verify_token(sessions.create_access_token(8, 3, 0), "access")["sub"] == "8"
