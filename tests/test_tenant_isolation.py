"""Row-level security between tenants (roadmap FC0 step 4 and proof PR7): a query sees only the rows of the
tenant bound to its transaction, and a query without a tenant sees nothing."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from backend.app.core.database import set_tenant_context

pytestmark = pytest.mark.postgres


@pytest.fixture
def two_tenants(pg_engine):
    """Two tenants with one audit event each, written as each tenant. Names are unique, so nothing is cleaned up:
    the trail is append-only, and the test database is rebuilt at the start of every session."""
    suffix = uuid.uuid4().hex[:8]
    with Session(pg_engine) as db, db.begin():
        ids = [db.execute(text("INSERT INTO tenants (tenant_key, display_name, status, configuration, created_at) "
                               "VALUES (:key, :key, 'active', '{}', now()) RETURNING id"), {"key": f"{key}-{suffix}"}).scalar_one()
               for key in ("tenant-a", "tenant-b")]
    for tenant_id in ids:
        with Session(pg_engine) as db, db.begin():
            set_tenant_context(db, tenant_id)
            db.execute(text("INSERT INTO audit_events (tenant_id, action, resource_type, resource_id, details, created_at) "
                            "VALUES (:t, 'case.opened', 'case', '1', '{}', now())"), {"t": tenant_id})
    return ids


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


# ── Proof PR7 against the real models (roadmap FC2 step 1) ───────────────────

from sqlalchemy.exc import IntegrityError  # noqa: E402

from backend.app.core.database import set_email_context, set_user_context  # noqa: E402


def _insert(db: Session, sql: str, **params) -> int:
    return db.execute(text(sql + " RETURNING id"), params).scalar_one()


@pytest.fixture
def two_workspaces(pg_engine, two_tenants):
    """In each tenant: one project, one carteira, one person with a membership. The same person also belongs to tenant B."""
    tenant_a, tenant_b = two_tenants
    rows = {}
    with Session(pg_engine) as db, db.begin():
        suffix = uuid.uuid4().hex[:8]
        rows["person"] = _insert(db, "INSERT INTO users (username, created_at) VALUES (:n, now())", n=f"ana-{suffix}")
        rows["other"] = _insert(db, "INSERT INTO users (username, created_at) VALUES (:n, now())", n=f"bruno-{suffix}")
    for key, tenant_id in (("a", tenant_a), ("b", tenant_b)):
        with Session(pg_engine) as db, db.begin():
            set_tenant_context(db, tenant_id)
            rows[f"project_{key}"] = _insert(db, "INSERT INTO projects (tenant_id, project_key, name, template_key, template_version, "
                                             "status, created_at) VALUES (:t, 'oficios', 'Ofícios', 'juridico_oficios', '1', 'active', now())",
                                             t=tenant_id)
            rows[f"carteira_{key}"] = _insert(db, "INSERT INTO carteiras (tenant_id, project_id, name, model_restrictions, status, "
                                              "created_at) VALUES (:t, :p, 'Cível', '{}', 'active', now())",
                                              t=tenant_id, p=rows[f"project_{key}"])
            rows[f"membership_{key}"] = _insert(db, "INSERT INTO tenant_memberships (tenant_id, user_id, status, created_at) "
                                                "VALUES (:t, :u, 'active', now())", t=tenant_id, u=rows["person"])
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, tenant_b)
        rows["membership_other"] = _insert(db, "INSERT INTO tenant_memberships (tenant_id, user_id, status, created_at) "
                                           "VALUES (:t, :u, 'active', now())", t=tenant_b, u=rows["other"])
    return rows


def test_rls_cross_tenant_carteira_reference_is_rejected(pg_engine, two_tenants, two_workspaces):
    _, tenant_b = two_tenants
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, tenant_b)
        with pytest.raises(IntegrityError):
            db.execute(text("INSERT INTO carteiras (tenant_id, project_id, name, model_restrictions, status, created_at) "
                            "VALUES (:t, :p, 'Intrusa', '{}', 'active', now())"),
                       {"t": tenant_b, "p": two_workspaces["project_a"]})


def test_rls_cross_tenant_grant_on_membership_is_rejected(pg_engine, two_tenants, two_workspaces):
    _, tenant_b = two_tenants
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, tenant_b)
        with pytest.raises(IntegrityError):
            db.execute(text("INSERT INTO access_grants (tenant_id, membership_id, role, created_at) "
                            "VALUES (:t, :m, 'tenant_admin', now())"), {"t": tenant_b, "m": two_workspaces["membership_a"]})


def test_rls_projects_and_carteiras_visible_only_in_their_tenant(pg_engine, two_tenants, two_workspaces):
    tenant_a, _ = two_tenants
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, tenant_a)
        projects = db.execute(text("SELECT id FROM projects")).scalars().all()
        carteiras = db.execute(text("SELECT id FROM carteiras")).scalars().all()
    assert projects == [two_workspaces["project_a"]] and carteiras == [two_workspaces["carteira_a"]]


def test_rls_person_reads_own_memberships_in_every_tenant_and_no_one_elses(pg_engine, two_workspaces):
    with Session(pg_engine) as db, db.begin():
        set_user_context(db, two_workspaces["person"])
        visible = set(db.execute(text("SELECT id FROM tenant_memberships")).scalars())
    assert visible == {two_workspaces["membership_a"], two_workspaces["membership_b"]}


def test_rls_person_reads_invitations_to_their_address_in_every_tenant_and_no_others(pg_engine, two_tenants):
    suffix = uuid.uuid4().hex[:8]
    mine, theirs = f"ana-{suffix}@a.test", f"bia-{suffix}@a.test"
    for tenant_id, recipient in ((two_tenants[0], mine), (two_tenants[1], mine), (two_tenants[1], theirs)):
        with Session(pg_engine) as db, db.begin():
            set_tenant_context(db, tenant_id)
            db.execute(text("INSERT INTO user_invitations (tenant_id, normalized_recipient, initial_grants, delivery, "
                            "expires_at, created_at) VALUES (:t, :r, '[]', 'email', now() + interval '1 day', now())"),
                       {"t": tenant_id, "r": recipient})
    with Session(pg_engine) as db, db.begin():
        set_email_context(db, mine)
        visible = db.execute(text("SELECT tenant_id, normalized_recipient FROM user_invitations")).all()
    assert sorted(visible) == sorted([(two_tenants[0], mine), (two_tenants[1], mine)])


#: The platform's own tables whose `tenant_id` only says which office a row concerns, read by platform routes and
#: never through a tenant's session; their migrations say why each has no row-level policy.
PLATFORM_TABLES_WITH_A_TENANT_COLUMN = {
    "platform_events": "the console's trail; a row may belong to no tenant (migration 8a1c4e2f6b70)",
    "oauth_clients": "the platform's list of assistants; an office's own client is filtered by the services "
                     "(migration f6b8d0a2c4e7)",
}


def test_rls_every_table_with_a_tenant_column_is_forced(pg_engine):
    """A new tenant-owned table without row-level security fails here, before it can leak."""
    with pg_engine.connect() as connection:
        unprotected = connection.execute(text(
            "SELECT c.relname FROM pg_class c JOIN information_schema.columns col "
            "ON col.table_name = c.relname AND col.table_schema = 'public' AND col.column_name = 'tenant_id' "
            "WHERE c.relkind = 'r' AND NOT (c.relrowsecurity AND c.relforcerowsecurity)")).scalars().all()
    assert sorted(set(unprotected) - set(PLATFORM_TABLES_WITH_A_TENANT_COLUMN)) == []


def test_rls_application_role_owns_no_table(pg_engine):
    """A table owner can turn row-level security off; the role the API connects with owns nothing."""
    with pg_engine.connect() as connection:
        owned = connection.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
                                        "AND tableowner = current_user")).scalars().all()
    assert owned == []


@pytest.mark.parametrize("statement", [
    "UPDATE audit_events SET action = 'tenant.renamed'", "DELETE FROM audit_events",
    "UPDATE flow_versions SET title = 'changed'", "DELETE FROM flow_versions",
])
def test_write_once_tables_application_role_cannot_change_or_remove_rows(pg_engine, two_tenants, statement):
    """The trail is append-only, and a published flow version is never changed (a correction is a new version)."""
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, two_tenants[0])
        with pytest.raises(DBAPIError, match="permission denied"):
            db.execute(text(statement))
