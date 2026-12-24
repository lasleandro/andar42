"""Sign-in with Google through the API, against the PostgreSQL test database (roadmap FC2 step 2).

Google is faked (`fake_google`); the tenant mapping, invitations, row-level security and the trail are real.
"""

import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app import main
from backend.app.api import auth
from backend.app.config import Settings
from backend.app.core.access import Principal, get_principal
from backend.app.core.database import get_db, set_tenant_context, set_user_context
from backend.app.models import AuditEvent, Project, Tenant, User, UserInvitation
from backend.app.services import google_signin, sessions
from backend.app.services.tenant_choices import tenant_choices

pytestmark = pytest.mark.postgres


@pytest.fixture
def client(pg_engine, fake_google):
    factory = sessionmaker(bind=pg_engine)

    def test_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app = main.create_app(Settings(_env_file=None, pg_local_user="u", pg_local_password="p",
                                   frontend_dist="/nonexistent-andar42-bundle"))
    app.dependency_overrides[get_db] = test_db

    @app.get("/test/projects")
    def visible_projects(principal: Principal = Depends(get_principal), db=Depends(get_db)) -> list[str]:
        """What a member sees of the tenant data: the project names row-level security lets through."""
        return sorted(db.scalars(select(Project.name)))

    for buckets in (auth._SIGNIN_BUCKETS, auth._REFRESH_BUCKETS, auth._SWITCH_BUCKETS):
        buckets.clear()
    return TestClient(app)


def _tenant(pg_engine, *, jit: bool = False, invite: str | None = None, grants: list | None = None,
            project: str | None = None) -> Tenant:
    """A tenant on a fresh Workspace domain, with an optional pending invitation for `invite` (an address, or a local
    part in the tenant's domain) and an optional project."""
    domain = f"{uuid.uuid4().hex[:10]}.test"
    with sessionmaker(bind=pg_engine)() as db:
        tenant = Tenant(tenant_key=domain, display_name="Escritorio", status="active", google_hosted_domain=domain,
                        google_jit_enabled=jit, configuration={})
        db.add(tenant)
        db.flush()
        set_tenant_context(db, tenant.id)
        if invite:
            address = invite if "@" in invite else f"{invite}@{domain}"
            db.add(UserInvitation(tenant_id=tenant.id, normalized_recipient=address, initial_grants=grants or [],
                                  expires_at=datetime.now(timezone.utc) + timedelta(days=7)))
        if project:
            db.add(Project(tenant_id=tenant.id, project_key=project.lower(), name=project, template_key="oficios",
                           template_version="1"))
        db.commit()
        db.refresh(tenant)
        db.expunge(tenant)
    return tenant


def _sign_in(client, fake_google, domain: str, local: str = "ana", state: str | None = None, **claims):
    start = client.get("/api/v1/auth/google/start", follow_redirects=False)
    sent_state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    flow = google_signin.open_flow(client.cookies.get(google_signin.FLOW_COOKIE), sent_state)
    fake_google.id_token = fake_google.sign(flow, **{"sub": f"{local}-{domain}", "email": f"{local}@{domain}", "hd": domain,
                                                     **claims})
    return client.get(f"/api/v1/auth/google/callback?code=c&state={state or sent_state}", follow_redirects=False)


def _actions(pg_engine, tenant_id: int) -> list[str]:
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        return list(db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == tenant_id).order_by(AuditEvent.id)))


def test_auth_invited_person_signs_in_with_the_invitation_grants(client, fake_google, pg_engine):
    tenant = _tenant(pg_engine, invite="ana", grants=[{"role": "tenant_admin"}])
    response = _sign_in(client, fake_google, tenant.google_hosted_domain)
    assert response.status_code == 303 and response.headers["location"] == "http://app.test/"
    session = client.get("/api/v1/auth/session").json()
    assert session["tenant"]["id"] == tenant.id and session["roles"] == ["tenant_admin"]
    assert _actions(pg_engine, tenant.id) == ["membership.created", "invitation.redeemed", "auth.signed_in"]


def test_auth_returning_member_signs_in_without_an_invitation(client, fake_google, pg_engine):
    tenant = _tenant(pg_engine, invite="ana")
    _sign_in(client, fake_google, tenant.google_hosted_domain)
    client.cookies.clear()
    assert _sign_in(client, fake_google, tenant.google_hosted_domain).headers["location"] == "http://app.test/"


def test_auth_jit_tenant_admits_a_domain_account_with_no_roles(client, fake_google, pg_engine):
    tenant = _tenant(pg_engine, jit=True)
    _sign_in(client, fake_google, tenant.google_hosted_domain)
    assert client.get("/api/v1/auth/session").json()["roles"] == []


def test_auth_uninvited_account_is_refused_and_nothing_is_created(client, fake_google, pg_engine):
    tenant = _tenant(pg_engine)
    response = _sign_in(client, fake_google, tenant.google_hosted_domain)
    assert response.headers["location"] == "http://app.test/?signin=not_invited"
    assert sessions.ACCESS_COOKIE not in response.cookies
    with sessionmaker(bind=pg_engine)() as db:
        assert db.scalar(select(User).where(User.email == f"ana@{tenant.google_hosted_domain}")) is None
    assert _actions(pg_engine, tenant.id) == ["auth.sign_in_refused"]


def test_auth_account_of_an_unmapped_domain_is_refused(client, fake_google):
    response = _sign_in(client, fake_google, "nobody.test")
    assert response.headers["location"] == "http://app.test/?signin=no_tenant"


def test_auth_callback_with_another_state_fails(client, fake_google, pg_engine):
    tenant = _tenant(pg_engine, invite="ana")
    response = _sign_in(client, fake_google, tenant.google_hosted_domain, state="forged")
    assert response.headers["location"] == "http://app.test/?signin=failed"


def test_auth_session_without_a_token_is_unauthorized(client):
    response = client.get("/api/v1/auth/session")
    assert response.status_code == 401 and response.json()["detail"]["code"] == "AUTH_REQUIRED"


def test_auth_refresh_needs_the_csrf_header_and_renews_the_session(client, fake_google, pg_engine):
    tenant = _tenant(pg_engine, invite="ana")
    _sign_in(client, fake_google, tenant.google_hosted_domain)
    assert client.post("/api/v1/auth/refresh").status_code == 403
    signed_in = sessions.verify_token(client.cookies.get(sessions.ACCESS_COOKIE), "access")["auth_time"]
    response = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": client.cookies.get("csrf_token")})
    assert response.status_code == 204 and sessions.ACCESS_COOKIE in response.cookies
    # The sign-in's time is the session's: a refresh does not make it recent again (roadmap CA2).
    renewed = sessions.verify_token(response.cookies[sessions.ACCESS_COOKIE], "access")
    assert signed_in > 0 and renewed["auth_time"] == signed_in


def test_auth_logout_ends_every_token_issued_before(client, fake_google, pg_engine):
    tenant = _tenant(pg_engine, invite="ana")
    _sign_in(client, fake_google, tenant.google_hosted_domain)
    access, refresh, csrf = (client.cookies.get(name) for name in (sessions.ACCESS_COOKIE, sessions.REFRESH_COOKIE, "csrf_token"))
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    client.cookies.clear()
    assert client.get("/api/v1/auth/session", headers={"Authorization": f"Bearer {access}"}).status_code == 401
    client.cookies.set(sessions.REFRESH_COOKIE, refresh, path=sessions.REFRESH_COOKIE_PATH)
    client.cookies.set("csrf_token", csrf)
    assert client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf}).status_code == 401
    assert _actions(pg_engine, tenant.id)[-1] == "auth.signed_out"


def _csrf(client) -> dict:
    return {"X-CSRF-Token": client.cookies.get("csrf_token")}


def test_auth_invitation_from_a_tenant_of_another_domain_is_redeemed(client, fake_google, pg_engine):
    home = _tenant(pg_engine)  # the account's domain has a tenant that did not invite it
    other = _tenant(pg_engine, invite=f"ana@{home.google_hosted_domain}")
    assert _sign_in(client, fake_google, home.google_hosted_domain).headers["location"] == "http://app.test/"
    assert client.get("/api/v1/auth/session").json()["tenant"]["id"] == other.id


def test_auth_switch_moves_the_session_and_shows_nothing_of_the_first_tenant(client, fake_google, pg_engine):
    home = _tenant(pg_engine, invite="ana", project="Home project")
    other = _tenant(pg_engine, invite=f"ana@{home.google_hosted_domain}", project="Other project")
    _sign_in(client, fake_google, home.google_hosted_domain)
    tenants = client.get("/api/v1/auth/tenants").json()["data"]
    assert {(row["id"], row["current"]) for row in tenants} == {(home.id, True), (other.id, False)}
    assert client.get("/test/projects").json() == ["Home project"]
    switched = client.post("/api/v1/auth/tenant", json={"tenant_id": other.id}, headers=_csrf(client))
    assert switched.status_code == 200 and switched.json()["tenant"]["id"] == other.id
    assert client.get("/test/projects").json() == ["Other project"]
    assert _actions(pg_engine, other.id)[-1] == "auth.tenant_switched"


@pytest.mark.parametrize("to_stranger, with_csrf, code", [(True, True, "ACCESS_DENIED"), (False, False, "CSRF_TOKEN_INVALID")],
                         ids=["not-a-member", "no-csrf"])
def test_auth_switch_to_a_tenant_without_membership_or_csrf_is_refused(client, fake_google, pg_engine, to_stranger,
                                                                         with_csrf, code):
    home, stranger = _tenant(pg_engine, invite="ana"), _tenant(pg_engine)
    _sign_in(client, fake_google, home.google_hosted_domain)
    response = client.post("/api/v1/auth/tenant", json={"tenant_id": stranger.id if to_stranger else home.id},
                           headers=_csrf(client) if with_csrf else {})
    assert response.status_code == 403 and response.json()["detail"]["code"] == code
    assert client.get("/api/v1/auth/session").json()["tenant"]["id"] == home.id


def test_auth_tenants_lists_the_roles_of_each_membership_and_keeps_the_session_tenant(client, fake_google, pg_engine):
    home = _tenant(pg_engine, invite="ana", grants=[{"role": "tenant_admin"}], project="Home project")
    other = _tenant(pg_engine, invite=f"ana@{home.google_hosted_domain}", project="Other project")
    with sessionmaker(bind=pg_engine)() as db:  # the platform's sandbox is told apart (roadmap PH4)
        db.get(Tenant, other.id).sandbox = True
        db.commit()
    _sign_in(client, fake_google, home.google_hosted_domain)
    rows = client.get("/api/v1/auth/tenants").json()["data"]
    assert {row["id"]: (row["roles"], row["sandbox"]) for row in rows} == {home.id: (["tenant_admin"], False),
                                                                            other.id: ([], True)}
    user_id = client.get("/api/v1/auth/session").json()["user"]["id"]
    with sessionmaker(bind=pg_engine)() as db:  # the request's tenant is bound again after the other tenants are read
        set_user_context(db, user_id)
        set_tenant_context(db, home.id)
        tenant_choices(db, user_id, home.id, limit=10)
        assert list(db.scalars(select(Project.name))) == ["Home project"]


@pytest.mark.parametrize("offices, operator, page", [(2, False, "/offices"), (1, True, "/offices"), (1, False, "/")],
                         ids=["two-offices", "operator", "one-office"])
def test_auth_sign_in_lands_on_the_offices_for_operators_and_members_of_several(client, fake_google, pg_engine, offices,
                                                                                operator, page):
    home = _tenant(pg_engine, invite="ana")
    if offices == 2:
        _tenant(pg_engine, invite=f"ana@{home.google_hosted_domain}")
    _sign_in(client, fake_google, home.google_hosted_domain)
    with sessionmaker(bind=pg_engine)() as db:
        user = db.scalars(select(User).where(User.email == f"ana@{home.google_hosted_domain}")).one()
        user.platform_operator = operator
        db.commit()
    client.cookies.clear()
    assert _sign_in(client, fake_google, home.google_hosted_domain).headers["location"] == f"http://app.test{page}"


def test_auth_consent_page_to_return_to_wins_over_the_offices(auth_settings):
    asked = "/oauth/consent?request_id=" + "a" * 32
    assert auth._back_to_app(return_to=asked, offices=True).headers["location"] == f"http://app.test{asked}"
