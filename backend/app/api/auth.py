"""Sign-in with Google, session refresh, sign-out and the current session (`/api/v1/auth`).

The two Google routes are browser navigations, so they answer with redirects: back to the app on success, or to the
app with `?signin=<reason>` on failure. The reason is one of a fixed set; the detail goes to the server log only.
"""

from __future__ import annotations

import logging
import re

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .. import error_codes
from ..config import get_settings
from ..core import crypto
from ..core.access import Principal, get_principal, load_principal, public
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Tenant, User
from ..services import avatars, google_signin, platform_admin, sessions
from ..services.audit import record_event
from ..services.csrf import require_csrf_header
from ..services.identity import SignInRefused, record_refusal, sign_in_with_google
from ..services.rate_limit import check_rate_limit
from ..services.request_context import resolve_client_address
from ..services.tenant_choices import lands_on_selection, tenant_choices

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_SIGNIN_BUCKETS: dict = {}
_REFRESH_BUCKETS: dict = {}
_SWITCH_BUCKETS: dict = {}
SIGNIN_REQUESTS_PER_MINUTE = 20
REFRESH_REQUESTS_PER_MINUTE = 60
SWITCH_REQUESTS_PER_MINUTE = 30
MAX_TENANTS_LISTED = 100


def _limit(request: Request, buckets: dict, max_requests: int) -> None:
    address = resolve_client_address(request.client.host if request.client else None, request.headers.get("x-forwarded-for"))
    check_rate_limit(buckets, address, max_requests=max_requests, window_seconds=60)


#: The pages sign-in may return to other than the home page: an assistant's consent request (roadmap MR5), and the
#: console's step that changes an assistant's return addresses after signing in again (roadmap CA2). Fixed shapes, so
#: the parameter cannot send the browser anywhere else.
RETURN_TO = re.compile(r"^(/oauth/consent\?request_id=[0-9a-f]{32}|/platform\?tab=assistants&redirects=[A-Za-z0-9._:-]{3,255})$")


def _back_to_app(reason: str | None = None, return_to: str | None = None, offices: bool = False) -> RedirectResponse:
    """`offices`: open the tenant selection page (roadmap TS1) rather than the home page, unless `return_to` names a
    page to come back to."""
    base = get_settings().frontend_url.rstrip("/")
    page = return_to if return_to and RETURN_TO.fullmatch(return_to) else ("/offices" if offices else "/")
    return RedirectResponse(f"{base}{page}" if reason is None else f"{base}/?signin={reason}",
                            status_code=status.HTTP_303_SEE_OTHER)


@router.get("/google/start", dependencies=[Depends(public)])
def google_start(request: Request, return_to: str | None = Query(None, max_length=320)) -> RedirectResponse:
    """Send the browser to Google with fresh flow material sealed into a short-lived cookie. `return_to`: a page to
    come back to (`RETURN_TO`); anything else returns to the home page."""
    _limit(request, _SIGNIN_BUCKETS, SIGNIN_REQUESTS_PER_MINUTE)
    if not google_signin.configured():
        return _back_to_app("unavailable")
    flow, url = google_signin.start_flow()
    if return_to and RETURN_TO.fullmatch(return_to):
        flow["return_to"] = return_to
    response = RedirectResponse(url, status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(google_signin.FLOW_COOKIE, google_signin.seal_flow(flow), httponly=True,
                        secure=get_settings().cookie_secure, samesite="lax", path=google_signin.FLOW_COOKIE_PATH,
                        max_age=google_signin.FLOW_SECONDS)
    return response


@router.get("/google/callback", dependencies=[Depends(public)])
def google_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None,
                    db: Session = Depends(get_db)) -> RedirectResponse:
    """Finish the code flow, resolve the person and the tenant, and open a session."""
    _limit(request, _SIGNIN_BUCKETS, SIGNIN_REQUESTS_PER_MINUTE)
    try:
        flow = google_signin.open_flow(request.cookies.get(google_signin.FLOW_COOKIE), state)
        if error or not code:
            raise google_signin.GoogleSignInError("Google returned no code")
        id_token, access_token = google_signin.exchange_code(code, flow)
        claims = google_signin.validate_id_token(id_token, flow, access_token)
    except (google_signin.GoogleSignInError, crypto.CryptoError, httpx.HTTPError, ValueError) as exc:
        logger.warning("google sign-in failed: %s", type(exc).__name__)
        return _without_flow(_back_to_app("failed"))
    try:
        signed_in = sign_in_with_google(db, claims)
        db.commit()
    except SignInRefused as refusal:
        db.rollback()
        record_refusal(db, refusal)
        db.commit()
        return _without_flow(_back_to_app(refusal.reason))
    offices = lands_on_selection(db, signed_in.user_id)
    response = _without_flow(_back_to_app(return_to=flow.get("return_to"), offices=offices))
    sessions.set_session_cookies(response, signed_in.user_id, signed_in.tenant_id, signed_in.session_version,
                                 sessions.now_timestamp())
    return response


def _without_flow(response: Response) -> Response:
    response.delete_cookie(google_signin.FLOW_COOKIE, path=google_signin.FLOW_COOKIE_PATH)
    return response


class LocalSignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=255)
    password: str = Field(max_length=256)


def _require_development_admin() -> None:
    if not platform_admin.enabled():
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Not found.")


@router.get("/local", dependencies=[Depends(public)])
def local_sign_in_available() -> dict:
    """Whether the development administrator can sign in here (404 when not)."""
    _require_development_admin()
    return {"enabled": True}


@router.post("/local", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(public)])
def local_sign_in(body: LocalSignIn, request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    """Sign in as the development administrator of `.env`. Development only; a JSON body, so a cross-site form
    cannot post it."""
    _limit(request, _SIGNIN_BUCKETS, SIGNIN_REQUESTS_PER_MINUTE)
    _require_development_admin()
    if not platform_admin.credentials_match(body.email, body.password):
        raise api_error(status.HTTP_401_UNAUTHORIZED, error_codes.INVALID_CREDENTIALS, "Wrong e-mail or password.")
    signed_in = platform_admin.sign_in(db)
    db.commit()
    sessions.set_session_cookies(response, signed_in.user_id, signed_in.tenant_id, signed_in.session_version,
                                 sessions.now_timestamp())


@router.post("/refresh", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(public)])
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    """New tokens from the refresh cookie, while the session and the membership are still valid. The sign-in's time
    is the session's, not the refresh's."""
    _limit(request, _REFRESH_BUCKETS, REFRESH_REQUESTS_PER_MINUTE)
    require_csrf_header(request)
    token = request.cookies.get(sessions.REFRESH_COOKIE)
    claims = sessions.verify_token(token, "refresh") if token else None
    principal = claims and load_principal(db, int(claims["sub"]), claims["tid"], claims["session_version"])
    if not principal:
        raise api_error(status.HTTP_401_UNAUTHORIZED, error_codes.AUTH_REQUIRED, "Sign in to continue.")
    sessions.set_session_cookies(response, principal.user_id, principal.tenant_id, principal.session_version,
                                 sessions.signed_in_at(claims))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, principal: Principal = Depends(get_principal),
           db: Session = Depends(get_db)) -> None:
    """End every session of this person: tokens issued before carry an older `session_version`."""
    require_csrf_header(request)
    user = db.get(User, principal.user_id)
    user.session_version = principal.session_version + 1
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="auth.signed_out",
                 resource_type="session", resource_id=principal.user_id)
    db.commit()
    sessions.clear_session_cookies(response)


def _session_body(db: Session, principal: Principal) -> dict:
    user = db.get(User, principal.user_id)
    tenant = db.get(Tenant, principal.tenant_id)
    return {"user": {"id": user.id, "email": user.email, "avatar": avatars.avatar_of(user),
                     "platform_operator": bool(user.platform_operator)},
            "tenant": {"id": tenant.id, "display_name": tenant.display_name},
            "roles": sorted(principal.roles)}


@router.get("/session")
def current_session(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """Who is signed in, in which tenant, with which roles."""
    return _session_body(db, principal)


@router.get("/tenants")
def my_tenants(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The tenants this person can switch to (their active memberships), the current one marked, with their roles in
    each (roadmap TS0). A person has few; the list is capped all the same."""
    return {"data": tenant_choices(db, principal.user_id, principal.tenant_id, MAX_TENANTS_LISTED)}


class TenantSwitch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tenant_id: int = Field(gt=0)


@router.post("/tenant")
def switch_tenant(body: TenantSwitch, request: Request, response: Response, principal: Principal = Depends(get_principal),
                  db: Session = Depends(get_db)) -> dict:
    """Start working in another tenant of this person: new tokens bound to it. The page reloads its data after."""
    _limit(request, _SWITCH_BUCKETS, SWITCH_REQUESTS_PER_MINUTE)
    require_csrf_header(request)
    target = load_principal(db, principal.user_id, body.tenant_id, principal.session_version)
    if target is None or db.get(Tenant, body.tenant_id).status != "active":
        raise api_error(status.HTTP_403_FORBIDDEN, error_codes.ACCESS_DENIED, "You do not have access to this.")
    record_event(db, tenant_id=target.tenant_id, actor_user_id=target.user_id, action="auth.tenant_switched",
                 resource_type="session", resource_id=target.user_id)
    db.commit()
    target.bind(db)
    sessions.set_session_cookies(response, target.user_id, target.tenant_id, target.session_version,
                                 principal.signed_in_at)
    return _session_body(db, target)
