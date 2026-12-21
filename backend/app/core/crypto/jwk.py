"""Signing and verifying JWTs through PyJWT (CRYPTOGRAPHY-PQC.md R1: a maintained library; R2: only this package calls it).

This replaces `python-jose`, which carries an unresolved advisory and has no path to ML-DSA. The two libraries differ in
places that matter for sign-in, and this module is where the difference is absorbed, once:

- **Verification always names its algorithms** (`algorithms` is required, never defaulted), so `alg: none` and algorithm
  confusion cannot be asked for by a token.
- **`at_hash`** is checked the way `python-jose` checked it (PyJWT does not check it): a token that carries `at_hash` must
  be verified together with its access token and match it. A token without `at_hash` is accepted whether or not an access
  token is given (measured against `python-jose` 3.5.0, not assumed).
- **`iat` is not checked against the clock here** (PyJWT would reject a token issued a second in the future); the Entra and
  Google validators check it themselves with their own 60 seconds of tolerance. When present it must be a number
  (`python-jose` refused a null or text `iat`; PyJWT does not look at it once the clock check is off).
- **A key may be a JWK dictionary** (as the published key sets are); it is turned into a key object here.
- **Errors** are `TokenError` (bad signature, malformed token, unusable key), `TokenClaimsError` (a claim failed) and
  `TokenExpiredError` (a claims error for `exp`). Callers catch these, never a library exception.

`sub` must be a string and `jti` a string when present, as in current PyJWT.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from typing import Any, Iterable, Mapping

import jwt as pyjwt

from .config import SIGNING_JWS_ALGORITHMS
from .errors import CryptoError


class TokenError(CryptoError):
    """The token could not be signed or verified: bad signature, malformed text, an unusable or unknown key.

    ``reason`` is a stable, bounded code (never the library's text, which can echo token content) that the sign-in
    callbacks store in the audit trail: `signature_invalid`, `token_invalid`, `token_expired`, `issuer_mismatch`,
    `audience_mismatch`, `token_claim_missing`, `token_claim_invalid`, `token_not_yet_valid`, `at_hash_invalid`."""

    def __init__(self, message: str = "token cannot be verified", *, reason: str = "token_invalid") -> None:
        super().__init__(f"{message} ({reason})")  # the code is safe to show: it names the refusal, never token content
        self.reason = reason


class TokenClaimsError(TokenError):
    """The signature held but a claim was refused: audience, issuer, a required claim, not-before, at_hash."""

    def __init__(self, message: str = "token claim refused", *, reason: str = "token_claim_invalid") -> None:
        super().__init__(message, reason=reason)


class TokenExpiredError(TokenClaimsError):
    """The `exp` claim is in the past."""

    def __init__(self, message: str = "token expired") -> None:
        super().__init__(message, reason="token_expired")


_CLAIM_ERRORS = (
    pyjwt.exceptions.InvalidAudienceError, pyjwt.exceptions.InvalidIssuerError, pyjwt.exceptions.MissingRequiredClaimError,
    pyjwt.exceptions.ImmatureSignatureError, pyjwt.exceptions.InvalidIssuedAtError, pyjwt.exceptions.InvalidSubjectError,
    pyjwt.exceptions.InvalidJTIError,
)


def _claims_error(exc: Exception) -> TokenClaimsError:
    if isinstance(exc, pyjwt.exceptions.InvalidIssuerError):
        reason = "issuer_mismatch"
    elif isinstance(exc, pyjwt.exceptions.InvalidAudienceError):
        reason = "audience_mismatch"
    elif isinstance(exc, pyjwt.exceptions.MissingRequiredClaimError):
        reason = "audience_mismatch" if getattr(exc, "claim", None) == "aud" else "token_claim_missing"
    elif isinstance(exc, pyjwt.exceptions.ImmatureSignatureError):
        reason = "token_not_yet_valid"
    else:
        reason = "token_claim_invalid"
    return TokenClaimsError("token claim refused", reason=reason)


_HASHES = {"256": hashlib.sha256, "384": hashlib.sha384, "512": hashlib.sha512}


def _key(key: Any) -> Any:
    if isinstance(key, Mapping):
        return pyjwt.PyJWK.from_dict(dict(key)).key
    return key


def sign(claims: Mapping[str, Any], key: Any, *, algorithm: str, headers: Mapping[str, Any] | None = None) -> str:
    """A compact JWT signed with the shared secret ``key``; ``headers`` are added to the standard ones.

    Only the algorithms of `SIGNING_JWS_ALGORITHMS` are accepted, so no classical public-key signature can be issued."""
    if algorithm not in SIGNING_JWS_ALGORITHMS:
        raise TokenError("token cannot be signed")
    try:
        return pyjwt.encode(dict(claims), _key(key), algorithm=algorithm, headers=dict(headers) if headers else None)
    except (pyjwt.PyJWTError, TypeError, ValueError, NotImplementedError) as exc:
        raise TokenError("token cannot be signed") from exc


def secret_kid(secret: str) -> str:
    """A short, stable key id for a shared secret: 8 bytes of an HMAC of a fixed label under the secret. It identifies the
    key without being usable to recover it."""
    return hmac.new(secret.encode(), b"andar42-jwt-kid", hashlib.sha256).digest()[:8].hex()


def unverified_header(token: str) -> dict[str, Any]:
    """The JOSE header, read without verifying anything: only for choosing which key to verify with."""
    try:
        return pyjwt.get_unverified_header(token)
    except (pyjwt.PyJWTError, TypeError, ValueError) as exc:
        raise TokenError("malformed token") from exc


def at_hash(access_token: str, algorithm: str) -> str:
    """The `at_hash` claim for an access token issued with an ID token signed with ``algorithm`` (RFC 9068 / OIDC Core 3.1.3.6)."""
    digest = _HASHES[algorithm[-3:]](access_token.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest[: len(digest) // 2]).decode("ascii").rstrip("=")


def verify(token: str, key: Any, *, algorithms: Iterable[str], audience: str | Iterable[str] | None = None,
           issuer: str | Iterable[str] | None = None, require: Iterable[str] = (), verify_exp: bool = True,
           verify_nbf: bool = True, verify_aud: bool = True, verify_iss: bool = True, access_token: str | None = None,
           leeway: int = 0) -> dict[str, Any]:
    """The claims of a token whose signature and claims hold. ``algorithms`` is required."""
    algorithms = list(algorithms)
    if not algorithms:
        raise ValueError("algorithms must be named")
    options = {"verify_exp": verify_exp, "verify_nbf": verify_nbf, "verify_aud": verify_aud, "verify_iat": False,
               "verify_iss": verify_iss, "require": list(require)}
    try:
        claims = pyjwt.decode(token, _key(key), algorithms=algorithms, audience=audience,
                              issuer=issuer if verify_iss else None, options=options, leeway=leeway)
        alg = pyjwt.get_unverified_header(token)["alg"]
    except pyjwt.ExpiredSignatureError as exc:
        raise TokenExpiredError("token expired") from exc
    except _CLAIM_ERRORS as exc:
        raise _claims_error(exc) from exc
    except pyjwt.exceptions.InvalidSignatureError as exc:
        raise TokenError("token signature does not verify", reason="signature_invalid") from exc
    except (pyjwt.PyJWTError, TypeError, ValueError, KeyError, NotImplementedError) as exc:
        raise TokenError("token cannot be verified") from exc
    issued_at = claims.get("iat", 0)
    if isinstance(issued_at, bool) or not isinstance(issued_at, (int, float)):
        raise TokenClaimsError("iat must be a number", reason="token_claim_invalid")
    if "at_hash" in claims:
        if access_token is None:
            raise TokenClaimsError("at_hash without an access token", reason="at_hash_invalid")
        try:
            expected = at_hash(access_token, alg)
        except (KeyError, UnicodeEncodeError) as exc:
            raise TokenClaimsError("at_hash cannot be checked", reason="at_hash_invalid") from exc
        if not isinstance(claims["at_hash"], str) or not hmac.compare_digest(claims["at_hash"], expected):
            raise TokenClaimsError("at_hash does not match the access token", reason="at_hash_invalid")
    return claims
