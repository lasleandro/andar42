"""Google code flow with PKCE (ported from Kirya Core's `google_oidc.py`).

Sign-in is authentication only: the scope is `openid email profile`, no refresh token is requested and no Google API
is called afterwards. The endpoints are Google's own and fixed here, never taken from token content.

Andar 42 has one platform registration (settings), where Kirya keeps one per deployment in the database. The flow
material (state, nonce, PKCE verifier) is sealed with the envelope into a short-lived HttpOnly cookie, where Kirya
keeps it in a table. The hosted-domain claim (`hd`) of the signed ID token, not the `hd` request hint, decides
which tenant an account belongs to (`services/identity.py`).
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import httpx

from ..config import get_settings
from ..core import crypto
from . import federated_jwks
from .app_keyring import get_keyring

AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
SCOPE = "openid email profile"
FLOW_COOKIE = "google_flow"
FLOW_COOKIE_PATH = "/api/v1/auth/google"
FLOW_SECONDS = 600
_FLOW_PURPOSE = "google.flow"
_FLOW_CONTEXT = ("cookie",)
_MAX_SUBJECT = 255


class GoogleSignInError(ValueError):
    """The flow or the ID token cannot be trusted. The message is for the server log only."""


def configured() -> bool:
    settings = get_settings()
    return bool(settings.google_client_id and settings.google_client_secret)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def start_flow() -> tuple[dict[str, Any], str]:
    """New flow material and the authorization URL. The nonce sent is a digest, so the stored value never leaves."""
    settings = get_settings()
    flow = {"state": secrets.token_urlsafe(32), "nonce": secrets.token_urlsafe(32),
            "code_verifier": secrets.token_urlsafe(64), "issued_at": int(time.time())}
    challenge = base64.urlsafe_b64encode(hashlib.sha256(flow["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    params = {"client_id": settings.google_client_id, "redirect_uri": settings.google_redirect_url, "response_type": "code",
              "scope": SCOPE, "state": flow["state"], "nonce": digest(flow["nonce"]), "code_challenge": challenge,
              "code_challenge_method": "S256", "prompt": "select_account"}
    return flow, f"{AUTHORIZATION_URL}?{urlencode(params)}"


def seal_flow(flow: dict[str, Any]) -> str:
    return crypto.encrypt_field(json.dumps(flow).encode(), keyring=get_keyring(), purpose=_FLOW_PURPOSE, context=_FLOW_CONTEXT)


def open_flow(sealed: str | None, state: str | None) -> dict[str, Any]:
    """The flow of this browser, if it is authentic, recent and its state is the one Google sent back."""
    if not sealed or not state:
        raise GoogleSignInError("missing flow or state")
    try:
        flow = json.loads(crypto.decrypt_field(sealed, keyring=get_keyring(), purpose=_FLOW_PURPOSE, context=_FLOW_CONTEXT))
    except (crypto.CryptoError, ValueError) as exc:
        raise GoogleSignInError("flow cookie does not open") from exc
    if not isinstance(flow, dict) or not isinstance(flow.get("issued_at"), int):
        raise GoogleSignInError("flow is malformed")
    if time.time() - flow["issued_at"] > FLOW_SECONDS:
        raise GoogleSignInError("flow expired")
    if not crypto.tokens.equal(str(flow.get("state", "")), state):
        raise GoogleSignInError("state mismatch")
    return flow


def exchange_code(code: str, flow: dict[str, Any]) -> tuple[str, str | None]:
    """Redeem the code; returns `(id_token, access_token)`. The access token only verifies `at_hash`."""
    settings = get_settings()
    response = httpx.post(TOKEN_URL, timeout=settings.google_timeout_seconds, follow_redirects=False, data={
        "grant_type": "authorization_code", "code": code, "redirect_uri": settings.google_redirect_url,
        "client_id": settings.google_client_id, "client_secret": settings.google_client_secret,
        "code_verifier": flow["code_verifier"]})
    response.raise_for_status()
    body = response.json()
    if not isinstance(body, dict) or not isinstance(body.get("id_token"), str) or not body["id_token"]:
        raise GoogleSignInError("missing ID token")
    access_token = body.get("access_token")
    return body["id_token"], access_token if isinstance(access_token, str) else None


def validate_id_token(token: str, flow: dict[str, Any], access_token: str | None = None) -> dict[str, Any]:
    """Verify the signature and every claim sign-in relies on; any doubt raises. The account must be a Workspace one."""
    settings = get_settings()
    header = crypto.jwk.unverified_header(token)
    if header.get("alg") not in crypto.config.FEDERATED_ID_TOKEN_ALGORITHMS or not isinstance(header.get("kid"), str):
        raise GoogleSignInError("invalid signing key")
    claims = federated_jwks.decode(
        token, KEYS_URL, settings.google_timeout_seconds, header["kid"], lambda key: key.get("kty") == "RSA",
        algorithms=[header["alg"]], audience=settings.google_client_id, access_token=access_token,
        require=["exp", "iat", "sub", "aud"], verify_iss=False)
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleSignInError("invalid issuer")
    if not crypto.tokens.equal(str(claims.get("nonce", "")), digest(flow["nonce"])):
        raise GoogleSignInError("invalid nonce")
    subject = claims.get("sub")
    if not isinstance(subject, str) or not 0 < len(subject) <= _MAX_SUBJECT:
        raise GoogleSignInError("invalid subject")
    if type(claims.get("iat")) is not int or claims["iat"] > int(time.time()) + 60:
        raise GoogleSignInError("invalid issue time")
    if claims.get("azp") is not None and claims["azp"] != settings.google_client_id:
        raise GoogleSignInError("invalid authorized party")
    if isinstance(claims.get("aud"), list) and (len(claims["aud"]) != 1 or claims.get("azp") != settings.google_client_id):
        raise GoogleSignInError("invalid audience")
    if claims.get("email_verified") is not True or not isinstance(claims.get("email"), str):
        raise GoogleSignInError("unverified e-mail")
    if not isinstance(claims.get("hd"), str) or not claims["hd"]:
        raise GoogleSignInError("not a Workspace account")
    return claims
