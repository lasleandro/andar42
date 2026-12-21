"""Row-level security between tenants (roadmap FC0 step 4 and proof PR7): a query sees only the rows of the
tenant bound to its transaction, and a query without a tenant sees nothing."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from backend.app.core.database import set_tenant_context

pytestmark = pytest.mark.postgres


@pytest.fixture
def two_tenants(pg_engine):
    """Two tenants with one audit event each, written as each tenant. Removed after the test."""
    with Session(pg_engine) as db, db.begin():
        ids = [db.execute(text("INSERT INTO tenants (tenant_key, display_name, status, configuration, created_at) "
                               "VALUES (:key, :key, 'active', '{}', now()) RETURNING id"), {"key": key}).scalar_one()
               for key in ("tenant-a", "tenant-b")]
    for tenant_id in ids:
        with Session(pg_engine) as db, db.begin():
            set_tenant_context(db, tenant_id)
            db.execute(text("INSERT INTO audit_events (tenant_id, action, resource_type, resource_id, details, created_at) "
                            "VALUES (:t, 'case.opened', 'case', '1', '{}', now())"), {"t": tenant_id})
    yield ids
    for tenant_id in ids:
        with Session(pg_engine) as db, db.begin():
            set_tenant_context(db, tenant_id)
            db.execute(text("DELETE FROM audit_events WHERE tenant_id = :t"), {"t": tenant_id})
    with Session(pg_engine) as db, db.begin():
        db.execute(text("DELETE FROM tenants WHERE id = ANY(:ids)"), {"ids": ids})


def _visible_tenants(db: Session) -> list[int]:
    return [row[0] for row in db.execute(text("SELECT tenant_id FROM audit_events"))]


def test_rls_bound_tenant_sees_only_its_rows(pg_engine, two_tenants):
    tenant_a, tenant_b = two_tenants
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, tenant_a)
        assert _visible_tenants(db) == [tenant_a]
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, tenant_b)
        assert _visible_tenants(db) == [tenant_b]


def test_rls_without_tenant_context_sees_nothing(pg_engine, two_tenants):
    with Session(pg_engine) as db, db.begin():
        assert _visible_tenants(db) == []


def test_rls_tenant_context_does_not_outlive_its_transaction(pg_engine, two_tenants):
    """The setting is transaction-local, so a pooled connection never carries a tenant into the next request."""
    tenant_a, _ = two_tenants
    with pg_engine.connect() as connection:
        with Session(bind=connection) as db:
            set_tenant_context(db, tenant_a)
            assert _visible_tenants(db) == [tenant_a]
            db.commit()
            assert _visible_tenants(db) == []


def test_rls_write_for_another_tenant_is_refused(pg_engine, two_tenants):
    tenant_a, tenant_b = two_tenants
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, tenant_a)
        with pytest.raises(DBAPIError):
            db.execute(text("INSERT INTO audit_events (tenant_id, action, resource_type, resource_id, details, created_at) "
                            "VALUES (:t, 'case.opened', 'case', '2', '{}', now())"), {"t": tenant_b})


def test_rls_application_role_cannot_bypass(pg_engine):
    """The role the application connects with is neither a superuser nor exempt from row-level security."""
    with pg_engine.connect() as connection:
        superuser, bypass = connection.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")).one()
    assert (superuser, bypass) == (False, False)
