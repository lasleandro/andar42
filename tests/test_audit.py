"""The audit trail: conventions, the request origin on each event, and trust in forwarded addresses (FC2 step 5)."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.core.database import set_tenant_context
from backend.app.models import AuditEvent
from backend.app.services import request_context
from backend.app.services.audit import AuditConventionError, record_event, validate_event


@pytest.mark.parametrize("action, resource_type, details, cause", [
    ("Project.Created", "project", None, None),
    ("ontology.node_created", "project", None, None),
    ("project.created", "node", None, None),
    ("secret.rotated", "secret_reference", {"nested": [{"Token": "x"}]}, None),
    ("project.created", "project", None, "run 42"),
])
def test_validate_event_breaking_a_convention_is_refused(action, resource_type, details, cause):
    with pytest.raises(AuditConventionError):
        validate_event(action, resource_type, details, cause)


def test_validate_event_conforming_event_passes():
    validate_event("carteira.created", "carteira", {"name": "Cível"}, "run:42")


@pytest.fixture
def trusted_proxy(monkeypatch):
    monkeypatch.setattr(get_settings(), "trusted_proxy_cidrs", "10.0.0.0/24")


@pytest.mark.parametrize("peer, forwarded, expected", [
    ("203.0.113.9", "198.51.100.1", "203.0.113.9"),          # untrusted peer: the header is ignored
    ("10.0.0.5", "198.51.100.1", "198.51.100.1"),            # trusted proxy: its forwarded origin
    ("10.0.0.5", "1.2.3.4, 198.51.100.1", "198.51.100.1"),   # the left-most entry is client-chosen
    ("10.0.0.5", "not-an-ip", "10.0.0.5"),
])
def test_resolve_client_address_trusts_only_declared_proxies(trusted_proxy, peer, forwarded, expected):
    assert request_context.resolve_client_address(peer, forwarded) == expected


@pytest.mark.parametrize("value", ["", "0.0.0.0/0", "10.0.0.1,,", "nope"])
def test_require_trusted_proxy_cidrs_refuses_missing_or_broad_trust(value):
    with pytest.raises(ValueError):
        request_context.require_trusted_proxy_cidrs(value)


@pytest.mark.postgres
def test_record_event_written_with_the_change_and_stamped_with_origin(pg_engine):
    request_context.set_request_origin("198.51.100.7", "pytest-agent")
    try:
        with Session(pg_engine) as db, db.begin():
            tenant_id = db.execute(text("INSERT INTO tenants (tenant_key, display_name, status, configuration, created_at) "
                                        "VALUES (:k, 'T', 'active', '{}', now()) RETURNING id"),
                                   {"k": f"audit-{uuid.uuid4().hex[:8]}"}).scalar_one()
            set_tenant_context(db, tenant_id)
            record_event(db, tenant_id=tenant_id, actor_user_id=None, action="project.created", resource_type="project",
                         resource_id=7, details={"name": "Ofícios"}, case_id=3, cause="run:42")
        with Session(pg_engine) as db, db.begin():
            set_tenant_context(db, tenant_id)
            event = db.query(AuditEvent).filter_by(tenant_id=tenant_id).one()
            stored = (event.action, event.resource_id, event.case_id, event.cause, event.client_address, event.user_agent)
    finally:
        request_context.clear_request_origin()
    assert stored == ("project.created", "7", 3, "run:42", "198.51.100.7", "pytest-agent")


@pytest.mark.postgres
def test_record_event_rolled_back_with_the_change(pg_engine):
    with pytest.raises(RuntimeError), Session(pg_engine) as db, db.begin():
        tenant_id = db.execute(text("INSERT INTO tenants (tenant_key, display_name, status, configuration, created_at) "
                                    "VALUES (:k, 'T', 'active', '{}', now()) RETURNING id"),
                               {"k": f"audit-{uuid.uuid4().hex[:8]}"}).scalar_one()
        set_tenant_context(db, tenant_id)
        record_event(db, tenant_id=tenant_id, actor_user_id=None, action="tenant.created", resource_type="tenant",
                     resource_id=tenant_id)
        raise RuntimeError("the change fails")
    with Session(pg_engine) as db, db.begin():
        set_tenant_context(db, tenant_id)
        assert db.query(AuditEvent).filter_by(tenant_id=tenant_id).count() == 0
