"""Seed a year of a busy office into the local database and time every indicator over it (roadmap MR1 step 6).

Development only. The rows are written directly (no flow, no Google): a tenant of its own with the ofícios project,
`--cases-per-day` cases a day for a year, each with a run, its tasks, its events, a protocol deadline and a model
call. Then each indicator is computed over the last 30 days and over the whole year, several times, as the tenant's
administrator, and the median and p95 are printed. A daily rollup is added only if an indicator's p95 is over 1 s
on this data (roadmap §5).

    conda activate andar42
    python scripts/seed_report_volume.py               # seed (once) and time
    python scripts/seed_report_volume.py --time-only   # time the seeded tenant again
    python scripts/seed_report_volume.py --retire      # set the tenant aside
"""

from __future__ import annotations

import argparse
import random
import statistics
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from backend.app.config import get_settings  # noqa: E402
from backend.app.core.access import load_principal  # noqa: E402
from backend.app.core.database import set_tenant_context  # noqa: E402
from backend.app.models import (AccessGrant, Case, Deadline, Entry, FlowRun, FlowTask, FlowVersion, ModelCall,  # noqa: E402
                                OfficeEvent, Project, Tenant, TenantMembership, User)
from backend.app.services.indicator_catalog import catalogue  # noqa: E402
from backend.app.services.indicators import Question, compute_indicator  # noqa: E402

KEY = "andar42-report-volume"
PEOPLE = ("ana", "bruno", "carla", "davi", "elisa", "fabio")
#: The human steps of a case: node, function.
STEPS = (("conflict", "conflitos"), ("confirm_deadlines", "controladoria"), ("write_draft", "redacao"),
         ("review_send", "aprovacao"))
RUNS = 5


def _user(db: Session, tenant_id: int, name: str, role: str, project_id: int | None, function_key: str | None = None) -> int:
    address = f"{name}.{uuid.uuid4().hex[:6]}@volume.test"  # people are global: a second seed has new ones
    user = User(username=address, email=address)
    db.add(user)
    db.flush()
    membership = TenantMembership(tenant_id=tenant_id, user_id=user.id, status="active")
    db.add(membership)
    db.flush()
    db.add(AccessGrant(tenant_id=tenant_id, membership_id=membership.id, role=role, project_id=project_id,
                       function_key=function_key))
    return user.id


def _day(db: Session, ids: dict, day: date, count: int, rng: random.Random) -> None:
    """One day's cases, each with its run, tasks, events, deadline and model call."""
    tenant, project = ids["tenant"], ids["project"]
    for n in range(count):
        arrived = datetime.combine(day, datetime.min.time(), timezone.utc) + timedelta(minutes=rng.randint(480, 1080))
        case = Case(tenant_id=tenant, project_id=project, code=f"V-{day:%Y%m%d}-{n:03d}", title="Caso", status="open",
                    opened_at=arrived + timedelta(hours=1))
        db.add(case)
        db.flush()
        entry = Entry(tenant_id=tenant, project_id=project, source="gmail", source_key=uuid.uuid4().hex,
                      received_at=arrived, case_id=case.id, status="linked")
        run = FlowRun(tenant_id=tenant, project_id=project, flow_version_id=ids["version"], inputs={}, status="done",
                      created_at=arrived, finished_at=arrived + timedelta(hours=rng.randint(20, 120)))
        db.add_all([entry, run])
        db.flush()
        at = arrived
        events = [OfficeEvent(tenant_id=tenant, project_id=project, case_id=case.id, entry_id=entry.id, run_id=run.id,
                              actor_kind="system", verb="received", object_type="entry", occurred_at=arrived)]
        for node, role in STEPS:
            person = rng.choice(ids["people"])
            created, assigned = at, at + timedelta(hours=rng.uniform(0, 6))
            at = assigned + timedelta(hours=rng.uniform(0.2, 12))
            db.add(FlowTask(tenant_id=tenant, run_id=run.id, node=node, visit=1, title=node, role=role, decisions=["ok"],
                            bound={}, bound_digest="0" * 64, due_at=created + timedelta(hours=24), status="decided",
                            decision="ok", decided_by=person, decided_at=at, created_at=created, assignee_user_id=person,
                            assigned_at=assigned, assignment_reason=rng.choice(("continuity", "distribution", "taken"))))
            events.append(OfficeEvent(tenant_id=tenant, project_id=project, case_id=case.id, entry_id=entry.id,
                                      run_id=run.id, actor_kind="member", actor_user_id=person, verb="decided",
                                      object_type="task", occurred_at=at))
        events += [OfficeEvent(tenant_id=tenant, project_id=project, case_id=case.id, entry_id=entry.id, run_id=run.id,
                               actor_kind="agent", actor_ref="secretaria", verb="sent", object_type="message",
                               occurred_at=at + timedelta(minutes=5)),
                   OfficeEvent(tenant_id=tenant, project_id=project, case_id=case.id, run_id=run.id,
                               actor_kind="system", verb="completed", object_type="run", occurred_at=run.finished_at)]
        db.add_all([*events,
                    Deadline(tenant_id=tenant, case_id=case.id, kind="protocolo", status="active", created_at=arrived,
                             due_at=arrived + timedelta(days=rng.randint(2, 10)), confirmed_at=arrived + timedelta(hours=3)),
                    ModelCall(tenant_id=tenant, purpose="extract", model="volume", outcome="ok", case_id=case.id,
                              input_tokens=rng.randint(2000, 8000), output_tokens=rng.randint(200, 800), created_at=arrived)])


def seed(engine, cases_per_day: int) -> int:
    rng = random.Random(42)
    with sessionmaker(bind=engine)() as db:
        tenant = Tenant(tenant_key=KEY, display_name="Volume de indicadores", status="active", configuration={})
        db.add(tenant)
        db.flush()
        set_tenant_context(db, tenant.id)
        project = Project(tenant_id=tenant.id, project_key="oficios", name="Ofícios", template_key="oficios",
                          template_version="1")
        db.add(project)
        db.flush()
        version = FlowVersion(tenant_id=tenant.id, project_id=project.id, flow_key="oficio_intake", version=1,
                              title="Ofícios", definition={}, digest="0" * 64)
        db.add(version)
        db.flush()
        ids = {"tenant": tenant.id, "project": project.id, "version": version.id,
               "admin": _user(db, tenant.id, "admin", "tenant_admin", None),
               "people": [_user(db, tenant.id, name, "operator", project.id, STEPS[i % len(STEPS)][1])
                          for i, name in enumerate(PEOPLE)]}
        db.commit()
    today = datetime.now(timezone.utc).date()
    for offset in range(365, 0, -1):
        with sessionmaker(bind=engine)() as db:
            set_tenant_context(db, ids["tenant"])
            _day(db, ids, today - timedelta(days=offset), cases_per_day, rng)
            db.commit()
        if offset % 30 == 0:
            print(f"  {365 - offset} days seeded")
    return ids["tenant"]


def time_indicators(engine, tenant_id: int) -> None:
    with sessionmaker(bind=engine)() as db:
        set_tenant_context(db, tenant_id)
        admin = db.scalar(select(AccessGrant.membership_id).where(AccessGrant.role == "tenant_admin"))
        user = db.scalar(select(TenantMembership.user_id).where(TenantMembership.id == admin))
        principal = load_principal(db, user, tenant_id, 0)
        today = datetime.now(timezone.utc).date()
        year = Question("custom", today - timedelta(days=364), today)
        print(f"{'indicator':32} {'30 days (ms)':>18} {'a year (ms)':>18}")
        for indicator in catalogue({"oficios"}):
            cells = []
            for question in (Question("30d"), year):
                spent = []
                for _ in range(RUNS):
                    started = time.perf_counter()
                    compute_indicator(db, principal, indicator.key, question, datetime.now(timezone.utc))
                    spent.append((time.perf_counter() - started) * 1000)
                p95 = sorted(spent)[max(0, round(0.95 * RUNS) - 1)]
                cells.append(f"{statistics.median(spent):7.0f} / p95 {p95:5.0f}")
            print(f"{indicator.key:32} {cells[0]:>18} {cells[1]:>18}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases-per-day", type=int, default=40)
    parser.add_argument("--time-only", action="store_true", help="time the seeded tenant without seeding")
    parser.add_argument("--retire", action="store_true", help="set the seeded tenant aside")
    args = parser.parse_args(argv)
    settings = get_settings()
    if settings.environment.strip().lower() != "development":
        print("refused: the volume seed is for the local development database", file=sys.stderr)
        return 2
    engine = create_engine(settings.database_url(), pool_pre_ping=True, hide_parameters=True)
    try:
        with sessionmaker(bind=engine)() as db:
            tenant = db.scalars(select(Tenant).where(Tenant.tenant_key == KEY)).one_or_none()
            if args.retire:
                if tenant is not None:
                    tenant.tenant_key, tenant.status = f"{KEY}-retired-{tenant.id}", "retired"
                    db.commit()
                print("retired" if tenant else "nothing to retire")
                return 0
            tenant_id = tenant.id if tenant else None
        if tenant_id is None and not args.time_only:
            print(f"seeding a year at {args.cases_per_day} cases a day")
            tenant_id = seed(engine, args.cases_per_day)
        if tenant_id is None:
            print("nothing seeded yet: run without --time-only", file=sys.stderr)
            return 2
        time_indicators(engine, tenant_id)
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
