"""The origin check of a Gmail push: Pub/Sub's signed token (roadmap FC4 step 2, §7 "Webhooks").

The push subscription sends a Google-signed ID token for its own service account, with the audience the subscription
was given. Google signs it with the same keys as a sign-in token, so the key cache of the sign-in is reused.
"""

from __future__ import annotations

import time

import httpx

from ..config import get_settings
from ..core import crypto
from . import federated_jwks
from .google_signin import GOOGLE_ISSUERS, KEYS_URL


def verified(authorization: str | None) -> bool:
    """Whether the `Authorization` header carries a valid token of the configured push subscription. Without a
    configured audience and service account, nothing is verified."""
    settings = get_settings()
    if not settings.pubsub_push_audience or not settings.pubsub_push_service_account:
        return False
    if not authorization or not authorization.lower().startswith("bearer "):
        return False
    token = authorization[7:].strip()
    try:
        header = crypto.jwk.unverified_header(token)
        if header.get("alg") not in crypto.config.FEDERATED_ID_TOKEN_ALGORITHMS or not isinstance(header.get("kid"), str):
            return False
        claims = federated_jwks.decode(
            token, KEYS_URL, settings.google_timeout_seconds, header["kid"], lambda key: key.get("kty") == "RSA",
            algorithms=[header["alg"]], audience=settings.pubsub_push_audience, require=["exp", "iat", "aud", "email"],
            verify_iss=False)
    except (crypto.TokenError, ValueError, httpx.HTTPError):
        return False
    return (claims.get("iss") in GOOGLE_ISSUERS and claims.get("email_verified") is True
            and claims.get("email") == settings.pubsub_push_service_account
            and type(claims.get("iat")) is int and claims["iat"] <= int(time.time()) + 60)
