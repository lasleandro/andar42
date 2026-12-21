"""A tenant's secrets: the value in the store, a reference in the database (roadmap FC2 step 6). Real database."""

import os
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core import crypto
from backend.app.core.database import set_tenant_context
from backend.app.services.connector_secrets import LocalEncryptedSecretStore, SecretBinding, SecretStoreError
from backend.app.services.tenant_secrets import delete_secret, resolve_secret, store_secret

pytestmark = pytest.mark.postgres
KEY = {"purpose": "gemini_api_key", "label": "default"}


@pytest.fixture
def store(tmp_path):
    return LocalEncryptedSecretStore(tmp_path / "secrets.enc", crypto.StaticKeyring({"s1": os.urandom(32)}, "s1"))


def _tenant(pg_engine) -> int:
    with Session(pg_engine) as db, db.begin():
        return db.execute(text("INSERT INTO tenants (tenant_key, display_name, status, configuration, created_at) "
                               "VALUES (:k, :k, 'active', '{}', now()) RETURNING id"), {"k": uuid.uuid4().hex}).scalar_one()


def _session(pg_engine, tenant_id: int) -> Session:
    db = Session(pg_engine)
    set_tenant_context(db, tenant_id)
    return db


def _tenant_rows(db: Session, tenant_id: int) -> str:
    """Everything the database holds for the tenant's secrets and its trail, as text (a dump of those rows)."""
    rows = [*db.execute(text("SELECT * FROM secret_references WHERE tenant_id = :t"), {"t": tenant_id}),
            *db.execute(text("SELECT * FROM audit_events WHERE tenant_id = :t"), {"t": tenant_id})]
    return repr(rows)


def test_tenant_secret_is_resolved_and_the_database_holds_only_its_reference(pg_engine, store):
    tenant = _tenant(pg_engine)
    with _session(pg_engine, tenant) as db:
        store_secret(db, tenant_id=tenant, actor_user_id=None, value="AIza-canary-value", store=store, **KEY)
        db.commit()
        set_tenant_context(db, tenant)
        assert resolve_secret(db, tenant_id=tenant, store=store, **KEY) == "AIza-canary-value"
        dump = _tenant_rows(db, tenant)
    assert "AIza-canary-value" not in dump and "secret.stored" in dump


def test_tenant_secret_rotation_deletes_the_old_value_after_the_commit(pg_engine, store):
    tenant = _tenant(pg_engine)
    with _session(pg_engine, tenant) as db:
        old = store_secret(db, tenant_id=tenant, actor_user_id=None, value="old-value", store=store, **KEY)
        db.commit()
        set_tenant_context(db, tenant)
        old_binding = SecretBinding(old.provider, old.binding_id)
        store_secret(db, tenant_id=tenant, actor_user_id=None, value="new-value", store=store, **KEY)
        assert store.resolve(old_binding) == "old-value"  # still in use until the commit
        db.commit()
        set_tenant_context(db, tenant)
        assert resolve_secret(db, tenant_id=tenant, store=store, **KEY) == "new-value"
    with pytest.raises(SecretStoreError):
        store.resolve(old_binding)


def test_tenant_secret_rotation_rolled_back_keeps_the_old_value(pg_engine, store):
    tenant = _tenant(pg_engine)
    with _session(pg_engine, tenant) as db:
        store_secret(db, tenant_id=tenant, actor_user_id=None, value="old-value", store=store, **KEY)
        db.commit()
        set_tenant_context(db, tenant)
        store_secret(db, tenant_id=tenant, actor_user_id=None, value="new-value", store=store, **KEY)
        db.rollback()
        db.commit()  # a later commit must not run the abandoned deletion
        set_tenant_context(db, tenant)
        assert resolve_secret(db, tenant_id=tenant, store=store, **KEY) == "old-value"


def test_tenant_secret_deleted_leaves_the_store_after_the_commit(pg_engine, store):
    tenant = _tenant(pg_engine)
    with _session(pg_engine, tenant) as db:
        reference = store_secret(db, tenant_id=tenant, actor_user_id=None, value="value", store=store, **KEY)
        db.commit()
        set_tenant_context(db, tenant)
        binding = SecretBinding(reference.provider, reference.binding_id)
        assert delete_secret(db, tenant_id=tenant, actor_user_id=None, store=store, **KEY)
        db.commit()
        set_tenant_context(db, tenant)
        assert resolve_secret(db, tenant_id=tenant, store=store, **KEY) is None
    with pytest.raises(SecretStoreError):
        store.resolve(binding)


def test_tenant_secret_of_another_tenant_cannot_be_resolved(pg_engine, store):
    owner, other = _tenant(pg_engine), _tenant(pg_engine)
    with _session(pg_engine, owner) as db:
        store_secret(db, tenant_id=owner, actor_user_id=None, value="value", store=store, **KEY)
        db.commit()
    with _session(pg_engine, other) as db:
        assert resolve_secret(db, tenant_id=owner, store=store, **KEY) is None


def test_tenant_secret_with_an_invalid_name_is_refused_before_storing(store):
    with pytest.raises(ValueError):
        store_secret(None, tenant_id=1, actor_user_id=None, purpose="Gemini Key", label="default", value="v", store=store)
