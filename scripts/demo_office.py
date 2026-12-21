"""Load a demonstration office into the local database: a tenant of its own with the ofícios project, and cases on
every desk of the virtual office.

Development only. While the script runs, Google and Gemini are the in-memory fakes of the tests
(`tests/fake_workspace.py`), so nothing leaves the machine. The cases go through the real flow, workers and
checkpointer. At the end the script:
- pauses the Workspace connection, so the platform's worker never calls Google for this tenant;
- removes the keys it used, so no fake key stays in the secret store.

A task decided on screen moves its case on until the next step that needs Google; there the run stops and shows on
the health page. The development administrator (`PLATFORM_ADMIN_EMAIL`) becomes the demo's administrator and holds
every function of the project. Switch to the demo from the tenant name in the header.

Stop `start_server.py` first: its worker would take the demo's runs from this script. Then:

    conda activate andar42
    python scripts/demo_office.py            # load it (does nothing when it is already there)
    python scripts/demo_office.py --retire   # set it aside, so the next load starts a new one
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))  # the in-memory Workspace and the PDF maker of the tests

from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from backend.app.config import Settings, get_settings  # noqa: E402
from backend.app.connectors.model import Completion  # noqa: E402
from backend.app.core.access import Principal, load_principal  # noqa: E402
from backend.app.core.database import set_tenant_context, set_user_context  # noqa: E402
from backend.app.flow_worker import FlowWorker, open_checkpointer  # noqa: E402
from backend.app.intake_worker import IntakeWorker  # noqa: E402
from backend.app.models import (AccessGrant, Case, Connection, Draft, FlowTask, Party, Project, SheetBinding,  # noqa: E402
                                Tenant, TenantMembership, User)
from backend.app.services import channels, flow_runs, flow_tasks, health, model_calls, tenant_secrets  # noqa: E402
from backend.app.services.audit import record_event  # noqa: E402
from backend.app.services.connections import SECRET_PURPOSE, secret_label  # noqa: E402
from backend.app.services.connector_secrets import SecretBinding  # noqa: E402
from backend.app.services.intake_actions import product_connectors  # noqa: E402
from backend.app.services.linking import name_key  # noqa: E402
from backend.app.services.templates import template_flows  # noqa: E402
from fake_workspace import FakeWorkspace  # noqa: E402
from oficios_office import (DRAFT_TEMPLATE, INTAKE_HEADER, INTAKE_TAB, REGISTER_HEADER, REGISTER_TAB,  # noqa: E402
                            SAMPLES)
from pdf_samples import make_pdf  # noqa: E402

DEMO_KEY = "andar42-demo"
DEMO_NAME = "Escritório de demonstração"
FUNCTIONS = ("controladoria", "conflitos", "redacao")
#: The office's team and the characters they chose (FC6b step 8), so each desk of the room has its person.
TEAM_AVATARS = {
    "ana.lima": {"body": "female", "skin": "olive", "hair": "long_straight", "hair_color": "dark_brown", "shirt": "rose",
                 "pants": "navy", "shoes": "black"},
    "rafael.souza": {"body": "male", "skin": "brown", "hair": "buzzcut", "hair_color": "black", "shirt": "sky",
                     "pants": "charcoal", "shoes": "brown"},
    "beatriz": {"body": "female", "skin": "black", "hair": "afro", "hair_color": "black", "shirt": "yellow",
                "pants": "slate", "shoes": "white"},
    "marina.costa": {"body": "female", "skin": "amber", "hair": "bangs_bun", "hair_color": "ginger", "shirt": "lavender",
                     "pants": "charcoal", "shoes": "black"},
}
TEMPLATE_DOCUMENT = "demo-answer-template"
#: The ofícios that arrive by e-mail: (process, issuer, term).
OFICIOS = {
    "secretaria": ("0004321-10.2026.8.26.0100", "1ª Vara Cível de São Paulo", "10 dias úteis"),
    "assistencia": ("0005555-20.2026.8.26.0224", "2ª Vara de Família de Guarulhos", "15 dias"),
    "controladoria": ("0007777-30.2026.5.02.0011", "11ª Vara do Trabalho de São Paulo", "5 dias úteis"),
    "arquivo": ("0008888-40.2026.4.03.6100", "Justiça Federal - 3ª Região", "20 dias"),
}


class MemorySecrets:
    """The secret store while the script runs: the keys it uses never reach the development store's file."""

    provider = "memory"

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def put(self, value: str) -> SecretBinding:
        binding = SecretBinding(self.provider, uuid.uuid4().hex)
        self.values[binding.binding_id] = value
        return binding

    def resolve(self, binding: SecretBinding) -> str:
        return self.values[binding.binding_id]

    def delete(self, binding: SecretBinding) -> None:
        self.values.pop(binding.binding_id, None)


@contextmanager
def memory_secrets() -> Iterator[None]:
    original = tenant_secrets.get_secret_store
    store = MemorySecrets()
    tenant_secrets.get_secret_store = lambda: store
    try:
        yield
    finally:
        tenant_secrets.get_secret_store = original


class OficioReader:
    """Reads an ofício as the model would: process, issuer, request and term, each cited from the page."""

    def __call__(self, key: str, model: str):
        class Provider:
            model_id = model

            def complete(self, request):
                source, page = re.findall(r"<<<SOURCE (doc:\d+) \S+ PAGE 1>>>\n(.*?)\n<<<END", request.prompt, re.S)[-1]
                issuer = page.strip().splitlines()[0].strip()
                reference = re.search(r"Processo (\S+)", page).group(1)
                term = re.search(r"prazo de (\d+ \w+(?: úteis)?)", page).group(1)

                def cite(name: str, value: str, excerpt: str) -> dict:
                    return {"name": name, "value": value, "source": source, "page": 1, "excerpt": excerpt}

                fields = [cite("reference", reference, reference), cite("issuer", issuer, issuer),
                          cite("request", "Informe os dados", "Informe os dados"),
                          cite("response_term", term, f"prazo de {term}")]
                return Completion(json.dumps({"fields": fields}), model, 50, 10)

            def check(self):
                pass

        return Provider()


class DemoOffice:
    """The demo tenant being loaded: its project, its fake Workspace and the two workers, kept to this tenant."""

    def __init__(self, engine: Engine, checkpointer, settings: Settings, admin_email: str, key: str):
        self.sessions = sessionmaker(bind=engine)
        self.workspace = FakeWorkspace()
        self.workspace.documents[TEMPLATE_DOCUMENT] = [DRAFT_TEMPLATE, 1]
        self.tenant, self.admin = self._tenant(admin_email, key)
        domain = f"demo{self.tenant}.andar42.local"  # unique: a retired demo keeps its addresses
        self.mailbox = f"controladoria@{domain}"
        self.intake_sheet, self.register_sheet = f"{domain}-intake", f"{domain}-register"
        self.workspace.sheets[(self.intake_sheet, INTAKE_TAB)] = [list(INTAKE_HEADER)]
        self.workspace.sheets[(self.register_sheet, REGISTER_TAB)] = [list(REGISTER_HEADER)]
        self.project, self.connection = self._project(domain)
        self.writer = self._person(f"beatriz@{domain}", "operator", "redacao", TEAM_AVATARS["beatriz"])
        self._person(f"ana.lima@{domain}", "operator", "controladoria", TEAM_AVATARS["ana.lima"])
        self._person(f"rafael.souza@{domain}", "operator", "conflitos", TEAM_AVATARS["rafael.souza"])
        self._person(f"marina.costa@{domain}", "external_approver", None, TEAM_AVATARS["marina.costa"])
        self._grant_admin()
        self.principal = self._principal(self.admin)
        with self.db() as db:
            flow_runs.publish(db, self.principal, self.project, template_flows("oficios")["oficio_intake"])
            model_calls.set_key(db, self.tenant, self.admin, "demo-" + "k" * 34, "gemini-2.5-flash")
            db.commit()
        workspace_for = lambda key, operator: self.workspace  # noqa: E731
        intake_settings = settings.model_copy(update={"pubsub_topic": "projects/andar42-demo/topics/gmail"})
        self.intake = IntakeWorker(engine, intake_settings, workspace_for=workspace_for, tenant_id=self.tenant)
        self.flows = FlowWorker(engine, checkpointer, tenant_id=self.tenant,
                                connectors=product_connectors(engine, workspace_for, OficioReader()))

    def db(self) -> Session:
        db = self.sessions()
        set_tenant_context(db, self.tenant)
        return db

    # Setting up

    def _tenant(self, admin_email: str, key: str) -> tuple[int, int]:
        with self.sessions() as db:
            user = db.scalars(select(User).where(func.lower(User.email) == admin_email)).one_or_none()
            if user is None:
                user = User(username=admin_email, email=admin_email)
                db.add(user)
                db.flush()
            set_user_context(db, user.id)
            tenant = Tenant(tenant_key=key, display_name=DEMO_NAME, status="active", configuration={})
            db.add(tenant)
            db.flush()
            set_tenant_context(db, tenant.id)
            membership = TenantMembership(tenant_id=tenant.id, user_id=user.id, status="active")
            db.add(membership)
            db.flush()
            db.add(AccessGrant(tenant_id=tenant.id, membership_id=membership.id, role="tenant_admin"))
            record_event(db, tenant_id=tenant.id, actor_user_id=user.id, action="tenant.created",
                         resource_type="tenant", resource_id=tenant.id, details={"demo": True})
            ids = tenant.id, user.id
            db.commit()
        return ids

    def _project(self, domain: str) -> tuple[int, int]:
        with self.db() as db:
            project = Project(tenant_id=self.tenant, project_key="oficios", name="Ofícios", template_key="oficios",
                              template_version="1", settings={"drive_root_folder_id": "root", "mode": "live",
                                                              "draft_template_document_id": TEMPLATE_DOCUMENT})
            db.add(project)
            db.flush()
            connection = Connection(tenant_id=self.tenant, project_id=project.id, kind="google_workspace",
                                    operator_subject=f"andar42@{domain}", mailboxes=[self.mailbox], state="ok",
                                    checks={}, checked_at=datetime.now(timezone.utc))
            db.add(connection)
            db.flush()
            tenant_secrets.store_secret(db, tenant_id=self.tenant, actor_user_id=self.admin, purpose=SECRET_PURPOSE,
                                        label=secret_label(connection.id), value="demo-service-account")
            db.add_all([
                SheetBinding(tenant_id=self.tenant, project_id=project.id, connection_id=connection.id,
                             purpose="intake", spreadsheet_id=self.intake_sheet, tab=INTAKE_TAB, key_column="Linha",
                             columns={"reference": "Processo", "party_name": "Parte", "party_document": "CPF/CNPJ",
                                      "summary": "Assunto"}, release_column="Situação", release_value="Liberado"),
                SheetBinding(tenant_id=self.tenant, project_id=project.id, connection_id=connection.id,
                             purpose="register", spreadsheet_id=self.register_sheet, tab=REGISTER_TAB,
                             key_column="Código", columns={"reference": "Processo", "title": "Título", "folder": "Pasta"})])
            ids = project.id, connection.id
            db.commit()
        return ids

    def _membership(self, db: Session, user_id: int) -> int:
        return db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user_id))

    def _person(self, email: str, role: str, function: str | None, avatar: dict[str, str]) -> Principal:
        """Another person of the office, holding one role (an `operator` one function) on the project, with the
        pixel avatar they chose."""
        with self.db() as db:
            user = User(username=email, email=email, avatar=avatar)
            db.add(user)
            db.flush()
            membership = TenantMembership(tenant_id=self.tenant, user_id=user.id, status="active")
            db.add(membership)
            db.flush()
            db.add(AccessGrant(tenant_id=self.tenant, membership_id=membership.id, role=role,
                               project_id=self.project, function_key=function))
            user_id = user.id
            db.commit()
        return self._principal(user_id)

    def _grant_admin(self) -> None:
        """Every function of the project, and the approval, so each desk's work is the administrator's to see."""
        with self.db() as db:
            membership = self._membership(db, self.admin)
            db.add_all([AccessGrant(tenant_id=self.tenant, membership_id=membership, role="operator",
                                    project_id=self.project, function_key=function) for function in FUNCTIONS])
            db.add(AccessGrant(tenant_id=self.tenant, membership_id=membership, role="external_approver",
                               project_id=self.project))
            db.commit()

    def _principal(self, user_id: int) -> Principal:
        with self.db() as db:
            version = db.scalar(select(User.session_version).where(User.id == user_id)) or 0
            return load_principal(db, user_id, self.tenant, version)

    # Work arriving and moving

    def settle(self) -> None:
        for _ in range(50):
            if not (self.intake.tick() | self.flows.tick()):
                return
        raise RuntimeError("the workers did not settle")

    def existing_case(self, sample: str) -> None:
        case = SAMPLES["cases"][sample]
        with self.db() as db:
            row = Case(tenant_id=self.tenant, project_id=self.project, code=f"OF-2025-{sample[:12]}",
                       reference=case["reference"], title=sample, status="open")
            db.add(row)
            db.flush()
            db.add(Party(tenant_id=self.tenant, case_id=row.id, name=case["party_name"],
                         name_key=name_key(case["party_name"]), document=case["party_document"]))
            db.commit()

    def release(self, sample: str) -> None:
        row = SAMPLES["sheet_rows"][sample]
        rows = self.workspace.sheets[(self.intake_sheet, INTAKE_TAB)]
        rows.append([f"L{len(rows)}", row["reference"], row["party_name"], row["party_document"], row["summary"],
                     "Liberado"])

    def arrive(self, reference: str, issuer: str, term: str, hours_ago: int) -> None:
        """An ofício arrives by e-mail with its PDF, and the workers settle."""
        message = self.workspace.deliver(self.mailbox, subject=f"Ofício - Processo {reference}",
                                         received_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
                                         attachments=(f"oficio-{reference[:7]}.pdf",))
        self.workspace.attachments[(message.message_id, "1")] = make_pdf(
            [f"{issuer}\nProcesso {reference}\nInforme os dados no prazo de {term}."])
        with self.db() as db:
            channels.accept(db, channels.GMAIL, self.mailbox, {"history_id": self.workspace.history_id}, None)
            db.commit()
        self.settle()

    def decide(self, node: str, decision: str, principal: Principal | None = None) -> int:
        """Decide the newest open task of `node`; the run's id."""
        with self.db() as db:
            task = db.scalars(select(FlowTask).where(FlowTask.node == node, FlowTask.status == "open")
                              .order_by(FlowTask.id.desc()).limit(1)).one()
            flow_tasks.decide(db, principal or self.principal, task.id, decision, task.bound_digest)
            run_id = task.run_id
            db.commit()
        self.settle()
        return run_id

    def complete_draft(self, run_id: int, number: str) -> None:
        """The lawyer fills in what the model could not read."""
        with self.db() as db:
            document = db.scalar(select(Draft.document_id).where(Draft.run_id == run_id))
        text = self.workspace.documents[document][0]
        self.workspace.write_document(document, text.replace("[PREENCHER: numero_oficio]", number))

    def close_off(self) -> None:
        """Pause the connection and remove the keys used: from here on the platform's worker calls nothing."""
        with self.db() as db:
            health.set_connection_paused(db, db.get(Connection, self.connection), True, self.admin)
            db.commit()

    def remove_keys(self) -> None:
        with self.db() as db:
            tenant_secrets.delete_secret(db, tenant_id=self.tenant, actor_user_id=self.admin, purpose=SECRET_PURPOSE,
                                         label=secret_label(self.connection))
            model_calls.remove_key(db, self.tenant, self.admin)
            db.commit()


def load(engine: Engine, checkpointer, settings: Settings, admin_email: str, key: str = DEMO_KEY) -> int | None:
    """Create the demo tenant and put work on every desk; its id, or None when a tenant with `key` exists."""
    admin_email = admin_email.strip().lower()
    with sessionmaker(bind=engine)() as db:
        if db.scalar(select(Tenant.id).where(Tenant.tenant_key == key)) is not None:
            return None
    with memory_secrets():
        demo = DemoOffice(engine, checkpointer, settings, admin_email, key)
        # Recepção and Cadastro: rows released in the intake sheet. A homonym waits for triage, a new client for
        # the conflict check.
        demo.existing_case("maria_civel")
        demo.existing_case("maria_trabalhista")
        demo.release("homonym")
        demo.release("new_matter")
        demo.settle()
        # Secretaria: an answer written by Beatriz, waiting for the administrator's approval.
        demo.arrive(*OFICIOS["secretaria"], hours_ago=30)
        demo.decide("conflict", "cleared")
        demo.decide("confirm_deadlines", "confirmed")
        with demo.db() as db:
            run_id = db.scalar(select(FlowTask.run_id).where(FlowTask.node == "write_draft", FlowTask.status == "open"))
        demo.complete_draft(run_id, "45/2026")
        demo.decide("write_draft", "ready", demo.writer)
        # Assistência: a draft to write. Controladoria: deadlines to confirm.
        demo.arrive(*OFICIOS["assistencia"], hours_ago=20)
        demo.decide("conflict", "cleared")
        demo.decide("confirm_deadlines", "confirmed")
        demo.arrive(*OFICIOS["controladoria"], hours_ago=6)
        demo.decide("conflict", "cleared")
        # Arquivo: cleared after the connection was paused, so filing it in Drive stops the run.
        demo.arrive(*OFICIOS["arquivo"], hours_ago=2)
        demo.close_off()
        demo.decide("conflict", "cleared")
        demo.remove_keys()
    return demo.tenant


def retire(db: Session, key: str = DEMO_KEY) -> bool:
    """Set the demo tenant aside: no one can switch to it, and its key is free for a new load. The caller commits."""
    tenant = db.scalars(select(Tenant).where(Tenant.tenant_key == key)).one_or_none()
    if tenant is None:
        return False
    tenant.tenant_key, tenant.status = f"{key}-retired-{tenant.id}", "retired"
    set_tenant_context(db, tenant.id)
    record_event(db, tenant_id=tenant.id, actor_user_id=None, action="tenant.retired", resource_type="tenant",
                 resource_id=tenant.id, details={"demo": True})
    return True


def worker_running(settings: Settings) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{settings.worker_port}/health/live", timeout=2):
            return True
    except OSError:
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--retire", action="store_true", help="set the demo tenant aside instead of loading it")
    args = parser.parse_args(argv)
    settings = get_settings()
    if settings.environment.strip().lower() != "development" or not settings.platform_admin_email:
        print("refused: the demo is for development, with PLATFORM_ADMIN_EMAIL set", file=sys.stderr)
        return 2
    engine = create_engine(settings.database_url(), pool_pre_ping=True, hide_parameters=True)
    try:
        if args.retire:
            with sessionmaker(bind=engine)() as db:
                done = retire(db)
                db.commit()
            print("demo retired" if done else "there is no demo to retire")
            return 0
        if worker_running(settings):
            print("refused: stop start_server.py first; its worker would take the demo's runs", file=sys.stderr)
            return 2
        checkpointer = open_checkpointer(engine.url)
        try:
            tenant = load(engine, checkpointer, settings, settings.platform_admin_email)
        finally:
            checkpointer.conn.close()
    finally:
        engine.dispose()
    if tenant is None:
        print(f"the demo is already loaded ({DEMO_KEY}); --retire sets it aside")
    else:
        print(f"demo tenant {tenant} loaded: sign in as the development administrator and switch to "
              f"'{DEMO_NAME}' in the header")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
