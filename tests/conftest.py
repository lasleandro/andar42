"""Shared test fixtures.

The PostgreSQL fixtures use the local test database (`<ANDAR42_LOCAL_DATABASE>_test`) on the server named in `.env`.
Its schema is dropped and rebuilt by Alembic once per test run (shared by the xdist workers), so the tests also prove the migrations run on a
clean database. Tests that need it carry the `postgres` marker.
"""

from __future__ import annotations

import functools
import json
import os
import time
import uuid

import httpx
import jwt
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from backend.app.config import PROJECT_ROOT, get_settings


def _alembic_config(connection) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.attributes["connection"] = connection
    return config


@pytest.fixture(scope="session")
def pg_engine():
    """An engine on the clean, migrated test database, connected as the application role (as the API is).

    The schema is rebuilt by the owner role, as a deployment migrates. Skips when the server cannot be reached."""
    settings = get_settings()
    database = f"{settings.andar42_local_database}_test"
    owner = create_engine(settings.database_url(database, migration=True), hide_parameters=True)
    # pytest-xdist workers of one run share the database: the first rebuilds it, under a lock, and marks the schema
    # with the run id; the others find the mark and reuse it. A run without workers always rebuilds.
    run_mark = f"test run {os.environ.get('PYTEST_XDIST_TESTRUNUID') or uuid.uuid4().hex}"
    try:
        with owner.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(4242)"))
            current = connection.scalar(text("SELECT obj_description('public'::regnamespace, 'pg_namespace')"))
            if current != run_mark:
                connection.execute(text("DROP SCHEMA public CASCADE"))
                # LangGraph's checkpoints: thread ids repeat run ids, which start again in a rebuilt schema
                connection.execute(text("DROP SCHEMA IF EXISTS lg CASCADE"))
                connection.execute(text("CREATE SCHEMA public"))
                connection.execute(text(f"COMMENT ON SCHEMA public IS '{run_mark}'"))  # rolled back with a failed migration
                command.upgrade(_alembic_config(connection), "head")
    except OperationalError as exc:  # the server cannot be reached; any other failure (a migration) fails the run
        pytest.skip(f"local PostgreSQL test database unavailable: {type(exc).__name__}")
    finally:
        owner.dispose()
    engine = create_engine(settings.database_url(database), hide_parameters=True)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def flow_checkpointer(pg_engine):
    """LangGraph's PostgreSQL checkpointer on the test database (schema `lg`), as the flow worker opens it."""
    from backend.app.flow_worker import open_checkpointer

    saver = open_checkpointer(pg_engine.url)
    yield saver
    saver.conn.close()


#: The Google client the sign-in tests act as. Never a real registration.
TEST_GOOGLE_CLIENT_ID = "andar42-test.apps.googleusercontent.com"


@pytest.fixture
def auth_settings(monkeypatch):
    """Settings with a session secret, an encryption key and a Google client, whatever `.env` holds.

    Environment variables take precedence over `.env`; the cached settings and keys are rebuilt around each test."""
    from backend.app.services import app_keyring, federated_jwks, sessions

    monkeypatch.setenv("JWT_SECRET_KEY", "s" * 48)
    monkeypatch.setenv("JWT_PREVIOUS_SECRET_KEY", "")
    monkeypatch.setenv("ENCRYPTION_KEY", "A" * 43)
    monkeypatch.setenv("ENCRYPTION_KEY_ID", "k1")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", TEST_GOOGLE_CLIENT_ID)
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("FRONTEND_URL", "http://app.test")
    monkeypatch.setenv("COOKIE_SECURE", "false")  # the test client speaks plain http

    def clear() -> None:
        get_settings.cache_clear()
        sessions._secrets.cache_clear()
        app_keyring.get_keyring.cache_clear()
        federated_jwks.clear()

    clear()
    yield get_settings()
    clear()


@functools.cache
def _google_test_key():
    """One RSA key per session: generating it is the slow part of a fake Google."""
    from cryptography.hazmat.primitives.asymmetric import rsa

    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeGoogle:
    """Google's key set and token endpoint, as the sign-in code calls them through httpx."""

    KID = "test-kid"

    def __init__(self) -> None:
        self.key = _google_test_key()
        self.id_token: str | None = None  # what the token endpoint answers next

    def jwks(self) -> dict:
        public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        return {"keys": [{**public, "kid": self.KID, "alg": "RS256", "use": "sig"}]}

    def sign(self, flow: dict, **overrides) -> str:
        """An ID token for `flow`; `overrides` change or (with None) remove claims."""
        from backend.app.services import google_signin

        now = int(time.time())
        claims = {"iss": "https://accounts.google.com", "aud": TEST_GOOGLE_CLIENT_ID, "azp": TEST_GOOGLE_CLIENT_ID,
                  "sub": "1001", "email": "ana@escritorio.test", "email_verified": True, "hd": "escritorio.test",
                  "iat": now, "exp": now + 300, "nonce": google_signin.digest(flow["nonce"])}
        claims.update(overrides)
        claims = {name: value for name, value in claims.items() if value is not None}
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": self.KID})

    def get(self, url, **_kwargs):
        return httpx.Response(200, json=self.jwks(), request=httpx.Request("GET", url))

    def post(self, url, **_kwargs):
        return httpx.Response(200, json={"id_token": self.id_token}, request=httpx.Request("POST", url))


@pytest.fixture
def fake_google(auth_settings, monkeypatch):
    from backend.app.services import federated_jwks, google_signin

    fake = FakeGoogle()
    monkeypatch.setattr(federated_jwks.httpx, "get", fake.get)
    monkeypatch.setattr(google_signin.httpx, "post", fake.post)
    return fake


@pytest.fixture
def api_client(pg_engine, auth_settings):
    """The API on the test database, as the application role. Members authenticate with `member_headers`."""
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker

    from backend.app import main
    from backend.app.api import guards, hooks
    from backend.app.config import Settings
    from backend.app.core.database import get_db
    from backend.app.services import templates

    factory = sessionmaker(bind=pg_engine)

    def test_db():
        with factory() as db:
            yield db

    app = main.create_app(Settings(_env_file=None, pg_local_user="u", pg_local_password="p",
                                   frontend_dist="/nonexistent-andar42-bundle"))
    app.dependency_overrides[get_db] = test_db
    templates.configure(factory)
    guards._ADMIN_WRITE_BUCKETS.clear()
    guards._MEMBER_WRITE_BUCKETS.clear()
    hooks._BUCKETS.clear()
    return TestClient(app)


@pytest.fixture
def make_member(pg_engine, auth_settings):
    """`make_member(roles, tenant_id=None)`: a member (of a new tenant unless one is named) holding `roles`, as
    `(tenant_id, user_id, headers)`. The headers carry a Bearer token, so writes need no CSRF token."""
    from sqlalchemy.orm import sessionmaker

    from backend.app.core.database import set_tenant_context
    from backend.app.models import AccessGrant, Tenant, TenantMembership, User
    from backend.app.services import sessions

    def make(roles=(), tenant_id=None):
        suffix = uuid.uuid4().hex[:10]
        with sessionmaker(bind=pg_engine)() as db:
            if tenant_id is None:
                tenant = Tenant(tenant_key=suffix, display_name=suffix, status="active", configuration={})
                db.add(tenant)
                db.flush()
                tenant_id = tenant.id
            user = User(username=f"{suffix}@a.test", email=f"{suffix}@a.test")
            db.add(user)
            db.flush()
            set_tenant_context(db, tenant_id)
            membership = TenantMembership(tenant_id=tenant_id, user_id=user.id, status="active")
            db.add(membership)
            db.flush()
            db.add_all([AccessGrant(tenant_id=tenant_id, membership_id=membership.id, role=role) for role in roles])
            db.commit()
            token = sessions.create_access_token(user.id, tenant_id, 0)
            return tenant_id, user.id, {"Authorization": f"Bearer {token}"}

    return make


@pytest.fixture
def add_project(pg_engine):
    """`add_project(tenant_id)`: a project of the tenant on the founder customer's template, written as the tenant, with
    no flow published: the setup of tests about what a project holds, now that the Andar 42 team installs templates
    (roadmap WB4). Returns its id."""
    from sqlalchemy.orm import sessionmaker

    from backend.app.core.database import set_tenant_context
    from backend.app.models import Project

    def add(tenant_id, project_key="oficios", name="Ofícios"):
        with sessionmaker(bind=pg_engine)() as db:
            set_tenant_context(db, tenant_id)
            project = Project(tenant_id=tenant_id, project_key=project_key, name=name, template_key="oficios",
                              template_version="1", settings={}, status="active")
            db.add(project)
            db.flush()
            project_id = project.id
            db.commit()
            return project_id

    return add


@pytest.fixture
def operator(make_member, pg_engine):
    """A platform operator (a member of a new tenant, holding no role there), as `(tenant_id, user_id, headers)`."""
    from sqlalchemy import update
    from sqlalchemy.orm import sessionmaker

    from backend.app.models import User

    tenant_id, user_id, headers = make_member(())
    with sessionmaker(bind=pg_engine)() as db:
        db.execute(update(User).where(User.id == user_id).values(platform_operator=True))
        db.commit()
    return tenant_id, user_id, headers


class MemorySecretStore:
    """The secret store of a test: values in a dict, so no test writes the development store's file."""

    provider = "memory"

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def put(self, value: str):
        from backend.app.services.connector_secrets import SecretBinding

        binding = SecretBinding(self.provider, uuid.uuid4().hex)
        self.values[binding.binding_id] = value
        return binding

    def resolve(self, binding) -> str:
        return self.values[binding.binding_id]

    def delete(self, binding) -> None:
        self.values.pop(binding.binding_id, None)


@pytest.fixture
def memory_secrets(monkeypatch) -> MemorySecretStore:
    from backend.app.services import tenant_secrets

    store = MemorySecretStore()
    monkeypatch.setattr(tenant_secrets, "get_secret_store", lambda: store)
    return store


@pytest.fixture(scope="session")
def service_account_key() -> str:
    """A service account JSON key, shaped as Google issues them, on the session's test RSA key."""
    from cryptography.hazmat.primitives import serialization

    pem = _google_test_key().private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                           serialization.NoEncryption()).decode()
    return json.dumps({"type": "service_account", "project_id": "andar42-test", "private_key_id": "k1",
                       "private_key": pem, "client_email": "andar42@andar42-test.iam.gserviceaccount.com",
                       "client_id": "1", "token_uri": "https://oauth2.googleapis.com/token"})
