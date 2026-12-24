"""The OAuth server's rules (roadmap FC6 step 4), reduced from Kirya Core's `services/oauth_server.py`.

What is kept: pre-registered public clients with PKCE, an office's own confidential client (its secret is checked at
`/token` by `oauth_routes`), a pending request decided on a consent page by a signed-in person, a single-use code bound
to the tenant they chose by signing in, short access tokens and rotating refresh tokens (reusing a rotated one revokes
the family), and the tenant's policy (`ai_client_policy.is_client_allowed`), checked at consent, at exchange and
refresh, and on every call. What is cut: dynamic and metadata-document clients, MFA policy, external applications,
per-host redirect exceptions.

Two scopes, one per token: `andar42:read` for the offices' server (`/mcp/`), checked against the tenant's policy, and
`andar42:build` for the template builder (`/mcp-build/`, roadmap BM), given only to a platform operator (D-BM1). A
client holds the scopes the platform console gave it (`OAuthClient.scopes`, roadmap CA1), checked at `/authorize`, at
consent, exchange and refresh, and on every call.

The SDK checks the protocol (PKCE, redirect matching, error shapes); `mcp_adapter/oauth_provider.py` translates.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..core.database import tenant_transaction
from ..models import OAuthAuthorization, OAuthClient, OAuthToken, User
from .ai_client_policy import is_client_allowed
from .audit import record_event

SCOPE = "andar42:read"
BUILD_SCOPE = "andar42:build"
#: The offices' server's scopes; `ALL_SCOPES` adds the builder's.
OAUTH_SCOPES = (SCOPE,)
ALL_SCOPES = (SCOPE, BUILD_SCOPE)
REQUEST_MINUTES = 10
CODE_MINUTES = 5

Sessions = Callable[[], Session]


class OAuthServerError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int
    scope: str


@dataclass(frozen=True)
class TokenOwner:
    """Who an access token acts for: the person, in the tenant they consented in, through `client_id`."""

    tenant_id: int
    user_id: int
    client_id: str
    scopes: tuple[str, ...]
    expires_at: datetime


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# ── Clients ──────────────────────────────────────────────────────────────────


def get_client(db: Session, client_id: str) -> OAuthClient | None:
    return db.scalars(select(OAuthClient).where(OAuthClient.client_id == client_id,
                                                OAuthClient.status == "active")).one_or_none()


def builds(scopes: str) -> bool:
    """A request or token of the template builder."""
    return BUILD_SCOPE in scopes.split()


def holds(client: OAuthClient, scopes: str) -> bool:
    """Whether the client was given every one of `scopes` on the console (its uses, D-CA2)."""
    return set(scopes.split()) <= set(client.scopes.split())


def client_permitted(db: Session, tenant_id: int, client_id: str, scopes: str) -> bool:
    """An active client holding the scope; an office's request also on the tenant's list."""
    client = get_client(db, client_id)
    if client is None or not holds(client, scopes):
        return False
    return builds(scopes) or is_client_allowed(db, tenant_id, client_id)


def is_operator(db: Session, user_id: int) -> bool:
    user = db.get(User, user_id)
    return user is not None and user.platform_operator


# ── Authorization ────────────────────────────────────────────────────────────


def _requested_scope(scopes: list[str], resource: str | None, mcp_resource: str, builder_resource: str | None) -> str:
    """The one scope a request asks for: the builder's for the builder's address, the offices' otherwise. A request
    for both, or for a scope its resource does not serve, is refused (one scope per token)."""
    served = {mcp_resource.rstrip("/"): SCOPE}
    if builder_resource is not None:
        served[builder_resource.rstrip("/")] = BUILD_SCOPE
    target = resource.rstrip("/") if resource is not None else None
    if target is not None and target not in served:
        raise OAuthServerError("invalid_target", "The resource is not this server's")
    wanted = set(scopes) or {served[target] if target is not None else SCOPE}
    if len(wanted) != 1 or not wanted <= set(served.values()):
        raise OAuthServerError("invalid_scope", "Unknown scope")
    scope = wanted.pop()
    if target is not None and served[target] != scope:
        raise OAuthServerError("invalid_scope", "The scope is not this resource's")
    return scope


def start_authorization(db: Session, *, client_id: str, scopes: list[str], redirect_uri: str, explicit: bool,
                        code_challenge: str, state: str | None, resource: str | None, mcp_resource: str,
                        builder_resource: str | None = None) -> str:
    """Record a pending request; the person decides on the consent page. Returns its id. `builder_resource` is the
    builder's address when it is on. A scope the client does not hold is refused."""
    scope = _requested_scope(scopes, resource, mcp_resource, builder_resource)
    client = get_client(db, client_id)
    if client is None or not holds(client, scope):
        raise OAuthServerError("invalid_scope", "The client may not ask for this scope")
    request_id = uuid.uuid4().hex
    db.add(OAuthAuthorization(request_id=request_id, client_id=client_id, scopes=scope,
                              redirect_uri=redirect_uri, redirect_uri_provided_explicitly=explicit,
                              code_challenge=code_challenge, state=state, resource=resource,
                              expires_at=_now() + timedelta(minutes=REQUEST_MINUTES)))
    db.commit()
    return request_id


def pending_request(db: Session, request_id: str, now: datetime) -> tuple[OAuthAuthorization, OAuthClient] | None:
    row = db.execute(select(OAuthAuthorization, OAuthClient).join(OAuthClient, OAuthClient.client_id == OAuthAuthorization.client_id)
                     .where(OAuthAuthorization.request_id == request_id, OAuthAuthorization.status == "pending")).one_or_none()
    if row is None or aware(row[0].expires_at) <= now:
        return None
    return row[0], row[1]


def _redirect(request: OAuthAuthorization, values: dict[str, str]) -> str:
    query = values | ({"state": request.state} if request.state is not None else {})
    separator = "&" if "?" in request.redirect_uri else "?"
    return f"{request.redirect_uri}{separator}{urlencode(query)}"


def may_approve(db: Session, principal: Principal, request: OAuthAuthorization) -> bool:
    """Whether this person may approve this request: the client is permitted, and a builder's request is approved
    only by a platform operator (D-BM1)."""
    if builds(request.scopes) and not is_operator(db, principal.user_id):
        return False
    return client_permitted(db, principal.tenant_id, request.client_id, request.scopes)


def decide(db: Session, principal: Principal, request: OAuthAuthorization, approve: bool, issuer: str,
           now: datetime) -> str:
    """The person's decision, in the tenant of their session. Returns where to send the browser back to the client.
    A client the tenant does not allow, or a builder's request a non-operator approves, is refused before anything is
    recorded."""
    if approve and not may_approve(db, principal, request):
        raise OAuthServerError("client_not_allowed", "The tenant does not allow this assistant")
    request.tenant_id, request.user_id, request.decided_at = principal.tenant_id, principal.user_id, now
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id,
                 action="oauth.authorized" if approve else "oauth.denied", resource_type="oauth_client",
                 resource_id=request.client_id, details={"scopes": request.scopes})
    if not approve:
        request.status = "denied"
        return _redirect(request, {"error": "access_denied", "iss": issuer})
    code = secrets.token_urlsafe(32)
    request.status, request.code_digest = "approved", digest(code)
    request.expires_at = now + timedelta(minutes=CODE_MINUTES)
    return _redirect(request, {"code": code, "iss": issuer})


def _code_request(db: Session, client_id: str, code: str, now: datetime, lock: bool = False) -> OAuthAuthorization | None:
    query = select(OAuthAuthorization).where(OAuthAuthorization.code_digest == digest(code),
                                             OAuthAuthorization.status == "approved",
                                             OAuthAuthorization.client_id == client_id)
    request = db.scalars(query.with_for_update() if lock else query).one_or_none()
    return request if request is not None and aware(request.expires_at) > now else None


def code_tenant(sessions: Sessions, code: str) -> int | None:
    with sessions() as db:
        return db.scalar(text("SELECT oauth_code_tenant(:digest)"), {"digest": digest(code)})


def load_code(sessions: Sessions, client_id: str, code: str) -> dict | None:
    """The approved request a code stands for, as the SDK needs it; None for an unknown, used or expired code."""
    tenant_id = code_tenant(sessions, code)
    if tenant_id is None:
        return None
    with tenant_transaction(sessions, tenant_id) as db:
        request = _code_request(db, client_id, code, _now())
        if request is None:
            return None
        return {"scopes": request.scopes.split(), "expires_at": aware(request.expires_at).timestamp(),
                "client_id": request.client_id, "code_challenge": request.code_challenge,
                "redirect_uri": request.redirect_uri, "resource": request.resource,
                "redirect_uri_provided_explicitly": request.redirect_uri_provided_explicitly,
                "subject": str(request.user_id)}


def _issue(db: Session, *, tenant_id: int, user_id: int, client_id: str, scopes: str, resource: str | None,
           family_id: str, access_minutes: int, refresh_days: int, now: datetime) -> IssuedTokens:
    access, refresh = f"a42at_{secrets.token_urlsafe(32)}", f"a42rt_{secrets.token_urlsafe(32)}"
    common = {"tenant_id": tenant_id, "user_id": user_id, "client_id": client_id, "scopes": scopes,
              "resource": resource, "family_id": family_id}
    db.add_all([OAuthToken(token_digest=digest(access), kind="access", expires_at=now + timedelta(minutes=access_minutes),
                           **common),
                OAuthToken(token_digest=digest(refresh), kind="refresh", expires_at=now + timedelta(days=refresh_days),
                           **common)])
    return IssuedTokens(access, refresh, access_minutes * 60, scopes)


def exchange_code(sessions: Sessions, client_id: str, code: str, access_minutes: int, refresh_days: int) -> IssuedTokens:
    """Trade an approved code, once, for a new family of tokens."""
    tenant_id = code_tenant(sessions, code)
    if tenant_id is None:
        raise OAuthServerError("invalid_grant", "The authorization code is not valid")
    now = _now()
    with tenant_transaction(sessions, tenant_id) as db:
        request = _code_request(db, client_id, code, now, lock=True)
        if request is None or not client_permitted(db, tenant_id, client_id, request.scopes):
            raise OAuthServerError("invalid_grant", "The authorization code is not valid")
        request.status = "exchanged"
        return _issue(db, tenant_id=tenant_id, user_id=request.user_id, client_id=client_id, scopes=request.scopes,
                      resource=request.resource, family_id=uuid.uuid4().hex, access_minutes=access_minutes,
                      refresh_days=refresh_days, now=now)


# ── Tokens ───────────────────────────────────────────────────────────────────


def token_tenant(sessions: Sessions, token: str) -> int | None:
    with sessions() as db:
        return db.scalar(text("SELECT oauth_token_tenant(:digest)"), {"digest": digest(token)})


def load_refresh(sessions: Sessions, client_id: str, token: str) -> dict | None:
    tenant_id = token_tenant(sessions, token)
    if tenant_id is None:
        return None
    with tenant_transaction(sessions, tenant_id) as db:
        row = db.scalars(select(OAuthToken).where(OAuthToken.token_digest == digest(token), OAuthToken.kind == "refresh",
                                                  OAuthToken.client_id == client_id)).one_or_none()
        if row is None or row.revoked_at is not None or aware(row.expires_at) <= _now():
            return None
        return {"scopes": row.scopes.split(), "subject": str(row.user_id),
                "expires_at": int(aware(row.expires_at).timestamp())}


def _revoke_family(db: Session, family_id: str, now: datetime) -> None:
    db.execute(update(OAuthToken).where(OAuthToken.family_id == family_id, OAuthToken.revoked_at.is_(None))
               .values(revoked_at=now))


def exchange_refresh(sessions: Sessions, client_id: str, token: str, access_minutes: int,
                     refresh_days: int) -> IssuedTokens:
    """Rotate a refresh token. A token already rotated is a replay: the whole family is revoked."""
    tenant_id = token_tenant(sessions, token)
    if tenant_id is None:
        raise OAuthServerError("invalid_grant", "The refresh token is not valid")
    now = _now()
    with tenant_transaction(sessions, tenant_id) as db:
        row = db.scalars(select(OAuthToken).where(OAuthToken.token_digest == digest(token), OAuthToken.kind == "refresh",
                                                  OAuthToken.client_id == client_id).with_for_update()).one_or_none()
        if row is None or row.revoked_at is not None or aware(row.expires_at) <= now:
            raise OAuthServerError("invalid_grant", "The refresh token is not valid")
        if row.rotated_at is not None or not client_permitted(db, tenant_id, client_id, row.scopes):
            _revoke_family(db, row.family_id, now)
            db.commit()
            raise OAuthServerError("invalid_grant", "The refresh token is not valid")
        row.rotated_at = now
        return _issue(db, tenant_id=tenant_id, user_id=row.user_id, client_id=client_id, scopes=row.scopes,
                      resource=row.resource, family_id=row.family_id, access_minutes=access_minutes,
                      refresh_days=refresh_days, now=now)


def access_owner(sessions: Sessions, token: str) -> TokenOwner | None:
    """Who a live access token acts for, while its client is still permitted; None otherwise."""
    tenant_id = token_tenant(sessions, token)
    if tenant_id is None:
        return None
    with tenant_transaction(sessions, tenant_id) as db:
        row = db.scalars(select(OAuthToken).where(OAuthToken.token_digest == digest(token),
                                                  OAuthToken.kind == "access")).one_or_none()
        if row is None or row.revoked_at is not None or aware(row.expires_at) <= _now():
            return None
        if not client_permitted(db, tenant_id, row.client_id, row.scopes):
            return None
        return TokenOwner(row.tenant_id, row.user_id, row.client_id, tuple(row.scopes.split()), aware(row.expires_at))


def revoke(sessions: Sessions, token: str) -> None:
    """Revoke the family of a token (the SDK's revocation endpoint, when a client signs out)."""
    tenant_id = token_tenant(sessions, token)
    if tenant_id is None:
        return
    with tenant_transaction(sessions, tenant_id) as db:
        row = db.scalars(select(OAuthToken).where(OAuthToken.token_digest == digest(token))).one_or_none()
        if row is not None:
            _revoke_family(db, row.family_id, _now())
