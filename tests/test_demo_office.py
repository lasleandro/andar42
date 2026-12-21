"""The demonstration office loader (`scripts/demo_office.py`)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.app.core.access import load_principal
from backend.app.core.database import set_tenant_context
from backend.app.models import Connection, FlowRun, Project, SecretReference, Tenant, User
from backend.app.services import projection
from oficios_office import SETTINGS
from scripts import demo_office


@pytest.mark.postgres
def test_demo_office_load_puts_work_on_every_desk_then_calls_nothing_outside(pg_engine, flow_checkpointer):
    """About 3 s: four ofícios go through the graph with the Postgres checkpointer, which is what is shown."""
    key = f"demo-{uuid.uuid4().hex[:8]}"
    tenant = demo_office.load(pg_engine, flow_checkpointer, SETTINGS, f"{key}@a.test", key=key)
    assert demo_office.load(pg_engine, flow_checkpointer, SETTINGS, f"{key}@a.test", key=key) is None

    with sessionmaker(bind=pg_engine)() as db:
        admin = db.scalar(select(User.id).where(User.email == f"{key}@a.test"))
        principal = load_principal(db, admin, tenant, 0)
        set_tenant_context(db, tenant)
        body = projection.office(db, principal, datetime.now(timezone.utc), db.scalars(select(Project)).one())
        desks = {d["key"]: (d["tasks"], d["stalled"]) for d in body["desks"]}
        assert desks == {"recepcao": (1, 0), "cadastro": (1, 0), "arquivo": (0, 1), "controladoria": (1, 0),
                         "assistencia": (1, 0), "secretaria": (1, 0)}
        assert sorted(db.scalars(select(FlowRun.status))) == ["running"] * 5 + ["suspended"]
        assert db.scalars(select(Connection.paused)).one() is True
        assert db.scalar(select(func.count()).select_from(SecretReference)) == 0

        assert demo_office.retire(db, key) is True
        db.commit()
        assert db.get(Tenant, tenant).status == "retired"
        assert db.scalar(select(Tenant.id).where(Tenant.tenant_key == key)) is None
