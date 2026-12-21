"""The tenant bootstrap script (roadmap FC2 step 2)."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.models import AuditEvent
from scripts.create_tenant import create_tenant


@pytest.mark.postgres
def test_create_tenant_maps_the_domain_and_invites_the_admin(pg_engine):
    domain = f"{uuid.uuid4().hex[:10]}.test"
    with sessionmaker(bind=pg_engine)() as db:
        tenant, invitation = create_tenant(db, key=domain.split(".")[0], name="Escritorio", domain=domain.upper(),
                                           admin_email=f"Socia@{domain}")
        db.commit()
        set_tenant_context(db, tenant.id)
        actions = list(db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == tenant.id).order_by(AuditEvent.id)))
        assert tenant.google_hosted_domain == domain and invitation.normalized_recipient == f"socia@{domain}"
        assert invitation.initial_grants == [{"role": "tenant_admin"}]
        assert actions == ["tenant.created", "invitation.created"]


@pytest.mark.parametrize("domain, email", [("escritorio.test", "socia@outro.test"), ("not a domain", "a@not a domain")])
def test_create_tenant_with_an_admin_outside_the_domain_is_refused(domain, email):
    with pytest.raises(ValueError):
        create_tenant(None, key="escritorio", name="Escritorio", domain=domain, admin_email=email)
