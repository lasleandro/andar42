"""The actions of the intake flow, as connectors of the product's capabilities (roadmap FC4 step 6).

Internal actions (linking, reserving, attaching, opening, blocking, setting aside) change only the platform's rows.
Each is idempotent by its natural key (the entry's case), so a step repeated after a crash changes nothing more; a
simulated run performs them too, and a case it reserves is marked simulated.

Workspace actions (filing in Drive, the register row) act through the project's connection. They are idempotent as
well (`case_folders.py`, `sheets.py`), and each holds a lock on its case or its spreadsheet while it works, so two runs
about the same process never make two folders or two rows. A simulated run records them instead (`flow_runtime.py`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..config import get_settings
from ..connectors.workspace import GoogleWorkspace, Workspace
from ..core.crypto.tokens import content_digest
from ..core.database import tenant_transaction
from ..flows.effects import CallResult, Connector
from ..models import Case, Connection, Entry, FlowEffect, FlowRun, Project, SheetBinding
from . import alerts, deadlines
from .audit import record_event
from .case_folders import file_case
from .connections import service_account_key
from .extraction import extract_case
from .linking import link_entry, propose_link, reserve_for_entry
from .model_calls import ProviderFor, gemini_for
from .sheets import write_register
from .templates import template_ref, template_settings

CASE_LOCK_CLASS = 4247
SHEET_LOCK_CLASS = 4248
DRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/"


class Refused(Exception):
    """The action cannot be done as asked (an entry without a case to attach to): the call is denied."""


def _simulated(db: Session, key: str) -> bool:
    """Whether the run behind an effect key is a simulation (its intent is written before the call)."""
    return bool(db.scalar(select(FlowRun.simulation).join(FlowEffect, FlowEffect.run_id == FlowRun.id)
                          .where(FlowEffect.idempotency_key == key)))


def _settings(db: Session, entry: Entry) -> dict[str, Any]:
    return template_settings(template_ref(db.get(Project, entry.project_id)))


# ── Internal ─────────────────────────────────────────────────────────────────


def _propose(db: Session, entry: Entry, key: str) -> dict:
    link = propose_link(db, entry, _settings(db, entry)["link"]["reference_pattern"])
    if link.outcome == "confirmed":
        link_entry(db, entry, link.case_id)
    return {"link": link.outcome, "case": str(link.case_id or "")}


def _reserve(db: Session, entry: Entry, key: str) -> dict:
    settings = _settings(db, entry)
    case = reserve_for_entry(db, entry, pattern=settings["link"]["reference_pattern"], prefix=settings["case_prefix"],
                             simulated=_simulated(db, key), cause=f"entry:{entry.id}")
    entry.status = "linked"
    return {"case": str(case.id)}


def _attach(db: Session, entry: Entry, key: str) -> dict:
    if entry.case_id is None:
        raise Refused()
    if entry.status != "linked":
        entry.status = "linked"
        record_event(db, tenant_id=entry.tenant_id, actor_user_id=None, action="entry.linked", resource_type="entry",
                     resource_id=entry.id, case_id=entry.case_id, cause=f"entry:{entry.id}", details={})
    return {"case": str(entry.case_id)}


def _open(db: Session, entry: Entry, key: str) -> dict:
    if entry.case_id is None:
        raise Refused()
    case = db.get(Case, entry.case_id)
    if case.status == "reserved":
        case.status, case.opened_at = "open", datetime.now(timezone.utc)
        record_event(db, tenant_id=case.tenant_id, actor_user_id=None, action="case.opened", resource_type="case",
                     resource_id=case.id, case_id=case.id, cause=f"entry:{entry.id}", details={"case_code": case.code})
    return {"case": str(case.id)}


def _run_of(db: Session, key: str) -> int | None:
    return db.scalar(select(FlowEffect.run_id).where(FlowEffect.idempotency_key == key))


def _suggest_deadlines(db: Session, entry: Entry, key: str) -> dict:
    if entry.case_id is None:
        raise Refused()
    return {"status": deadlines.suggest(db, entry, _settings(db, entry), datetime.now(timezone.utc))}


def _activate_deadlines(db: Session, entry: Entry, key: str) -> dict:
    if entry.case_id is None:
        raise Refused()
    return {"status": deadlines.activate(db, entry, _settings(db, entry), _run_of(db, key))}


def _raise_urgent(db: Session, entry: Entry, key: str) -> dict:
    if entry.case_id is None:
        raise Refused()
    alerts.raise_urgent(db, db.get(Case, entry.case_id), _settings(db, entry), datetime.now(timezone.utc))
    return {}


def _set_aside(status: str) -> Callable[[Session, Entry, str], dict]:
    def act(db: Session, entry: Entry, key: str) -> dict:
        if entry.status != status:
            entry.status = status
            record_event(db, tenant_id=entry.tenant_id, actor_user_id=None, action=f"entry.{status}",
                         resource_type="entry", resource_id=entry.id, cause=f"entry:{entry.id}", details={})
        return {}

    return act


@dataclass
class InternalAction:
    """A platform action on one entry, in one transaction of the entry's tenant."""

    sessions: Callable[[], Session]
    act: Callable[[Session, Entry, str], dict]

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        return content_digest(inputs)

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        with tenant_transaction(self.sessions, tenant_id) as db:
            entry = db.get(Entry, int(inputs["entry"]))
            if entry is None:
                return CallResult("denied")
            try:
                outputs = self.act(db, entry, key)
            except Refused:
                db.rollback()
                return CallResult("denied")
            return CallResult("ok", outputs, reference=f"entry:{entry.id}")

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return None  # not recorded by key: doing it again is harmless


# ── Workspace ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class _Context:
    case_id: int
    case_code: str
    reference: str
    title: str
    folder: str | None
    settings: dict
    register: int | None
    key: str
    operator: str
    run_id: int | None


@dataclass
class WorkspaceAction:
    """An action on the project's Workspace for the case of one entry, under a lock (`lock_class`, case or sheet)."""

    engine: Engine
    act: Callable[["WorkspaceAction", int, _Context, Workspace], CallResult]
    workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace
    provider_for: ProviderFor | None = None

    @property
    def sessions(self) -> Callable[[], Session]:
        return sessionmaker(bind=self.engine)

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        return content_digest(inputs)

    def _context(self, tenant_id: int, entry_id: int, key: str) -> _Context | None:
        with tenant_transaction(self.sessions, tenant_id) as db:
            entry = db.get(Entry, entry_id)
            if entry is None or entry.case_id is None:
                return None
            case = db.get(Case, entry.case_id)
            connection = db.scalars(select(Connection).where(Connection.project_id == case.project_id,
                                                             Connection.kind == "google_workspace")).one()
            register = db.scalar(select(SheetBinding.id).where(SheetBinding.project_id == case.project_id,
                                                               SheetBinding.purpose == "register"))
            return _Context(case.id, case.code, case.reference or "", case.title, case.drive_folder_id,
                            _settings(db, entry), register, service_account_key(db, connection),
                            connection.operator_subject,
                            _run_of(db, key))

    def locked(self, lock_class: int, lock_id: int, work: Callable[[], CallResult]) -> CallResult:
        with self.engine.connect() as lock:
            lock.execute(text("SELECT pg_advisory_lock(:k, :id)"), {"k": lock_class, "id": lock_id})
            try:
                return work()
            finally:
                lock.execute(text("SELECT pg_advisory_unlock(:k, :id)"), {"k": lock_class, "id": lock_id})
                lock.commit()

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        context = self._context(tenant_id, int(inputs["entry"]), key)
        if context is None:
            return CallResult("denied")
        return self.act(self, tenant_id, context, self.workspace_for(context.key, context.operator))

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return None  # not recorded by key: doing it again finds what was done


def _file(action: WorkspaceAction, tenant_id: int, context: _Context, workspace: Workspace) -> CallResult:
    folders = context.settings["folders"]

    def work() -> CallResult:
        folder = file_case(action.sessions, tenant_id, context.case_id, workspace, folders["subfolders"], folders["originals"])
        return CallResult("ok", {"folder": folder}, reference=f"drive:{folder}")

    return action.locked(CASE_LOCK_CLASS, context.case_id, work)


def _register(action: WorkspaceAction, tenant_id: int, context: _Context, workspace: Workspace) -> CallResult:
    if context.register is None:
        return CallResult("denied")
    with tenant_transaction(action.sessions, tenant_id) as db:
        columns = set(db.get(SheetBinding, context.register).columns)
        folder = db.get(Case, context.case_id).drive_folder_id
    values = {"case_code": context.case_code, "reference": context.reference, "title": context.title,
              "folder": f"{DRIVE_FOLDER_URL}{folder}" if folder else ""}
    values = {name: value for name, value in values.items() if name in columns}

    def work() -> CallResult:
        outcome = write_register(action.sessions, tenant_id, context.register, context.case_code, values, workspace)
        return CallResult("denied" if outcome == "divergent" else "ok", reference=f"sheet:{outcome}")

    return action.locked(SHEET_LOCK_CLASS, context.register, work)


def _extract(action: WorkspaceAction, tenant_id: int, context: _Context, workspace: Workspace) -> CallResult:
    outcome, extraction_id = extract_case(action.sessions, tenant_id, context.case_id, workspace, context.settings,
                                          provider_for=action.provider_for, run_id=context.run_id)
    return CallResult("ok", {"outcome": outcome, "extraction": str(extraction_id)}, reference=f"extraction:{extraction_id}")


def product_connectors(engine: Engine, workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace,
                       provider_for: ProviderFor | None = None) -> dict[str, Connector]:
    """The connector of every capability in `flows/registry.PRODUCT_CATALOG`; `provider_for` builds the tenant's
    model (Gemini by default)."""
    from .answer_actions import answer_connectors  # it builds on this module's actions
    from .object_actions import object_connectors

    sessions = sessionmaker(bind=engine)
    provider_for = provider_for or gemini_for(get_settings())
    return answer_connectors(engine, workspace_for) | object_connectors(engine, workspace_for, provider_for) | {
        "entry.propose_link": InternalAction(sessions, _propose),
        "case.reserve": InternalAction(sessions, _reserve),
        "entry.attach": InternalAction(sessions, _attach),
        "case.open": InternalAction(sessions, _open),
        "entry.block": InternalAction(sessions, _set_aside("blocked")),
        "entry.discard": InternalAction(sessions, _set_aside("discarded")),
        "drive.file_case": WorkspaceAction(engine, _file, workspace_for),
        "sheet.register_case": WorkspaceAction(engine, _register, workspace_for),
        "case.extract": WorkspaceAction(engine, _extract, workspace_for, provider_for),
        "deadline.suggest": InternalAction(sessions, _suggest_deadlines),
        "deadline.activate": InternalAction(sessions, _activate_deadlines),
        "alert.urgent": InternalAction(sessions, _raise_urgent),
    }
