"""An office of the ofícios template, for the intake and panel tests: its flow published, a Workspace connection, an
intake and a register spreadsheet and a Drive root folder, with Google as the in-memory workspace. A member holds the
controladoria and conflitos functions; the intake and flow workers run when `settle()` is called."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone

import yaml
from sqlalchemy import func, select, update

from backend.app.config import Settings
from backend.app.connectors.model import Completion
from backend.app.core.access import load_principal
from backend.app.flow_worker import FlowWorker
from backend.app.intake_worker import IntakeWorker
from backend.app.models import ACCESS_ROLES, AccessGrant, Case, Connection, FlowTask, Party, Project, SheetBinding, TenantMembership
from backend.app.services import channels, flow_runs, flow_tasks, model_calls
from backend.app.services.case_folders import CASE_PROPERTY
from backend.app.services.intake_actions import product_connectors
from backend.app.services.linking import name_key
from backend.app.services.templates import TEMPLATES, template_flows, template_settings
from fake_workspace import FakeWorkspace
from pdf_samples import make_pdf
from workspace_tenant import Installed

SAMPLES = yaml.safe_load((TEMPLATES["oficios"].path / "samples" / "intake_samples.yaml").read_text(encoding="utf-8"))
TEMPLATE = template_settings("oficios")
INTAKE_TAB, REGISTER_TAB = "Liberações", "Ofícios"
INTAKE_HEADER = ["Linha", "Processo", "Parte", "CPF/CNPJ", "Assunto", "Situação"]
REGISTER_HEADER = ["Código", "Processo", "Título", "Pasta"]
REFERENCE = SAMPLES["sheet_rows"]["oficio_1234"]["reference"]
#: The office's Docs template for answers.
DRAFT_TEMPLATE = ("Ao {{orgao}}\nOfício {{numero_oficio}} - Processo {{processo}}\nEm resposta ao pedido: {{pedido}}\n"
                  "Protocolo até {{data_protocolo}}. Caso {{codigo}}.\n")
SETTINGS = Settings(_env_file=None, pg_local_user="u", pg_local_password="p", pubsub_topic="projects/p/topics/gmail")


class Office:
    def __init__(self, pg_engine, make_member, key, checkpointer, mode="live", provider_for=None):
        self.installed = installed = Installed(pg_engine, make_member, key=key)
        self.tenant, self.project = installed.tenant, installed.project
        self.workspace = FakeWorkspace()
        self.intake_sheet, self.register_sheet = installed.sheet, f"{installed.sheet}-register"
        self.workspace.sheets[(self.intake_sheet, INTAKE_TAB)] = [list(INTAKE_HEADER)]
        self.workspace.sheets[(self.register_sheet, REGISTER_TAB)] = [list(REGISTER_HEADER)]
        self.make_member = make_member
        self.workspace.documents["answer-template"] = [DRAFT_TEMPLATE, 1]
        with installed.db() as db:
            db.execute(update(Project).values(settings={"drive_root_folder_id": "root", "mode": mode,
                                                        "draft_template_document_id": "answer-template"}))
            db.execute(update(Connection).values(checked_at=datetime.now(timezone.utc)))
            db.add_all([
                SheetBinding(tenant_id=self.tenant, project_id=self.project, connection_id=installed.connection,
                             purpose="intake", spreadsheet_id=self.intake_sheet, tab=INTAKE_TAB, key_column="Linha",
                             columns={"reference": "Processo", "party_name": "Parte", "party_document": "CPF/CNPJ",
                                      "summary": "Assunto"}, release_column="Situação", release_value="Liberado"),
                SheetBinding(tenant_id=self.tenant, project_id=self.project, connection_id=installed.connection,
                             purpose="register", spreadsheet_id=self.register_sheet, tab=REGISTER_TAB, key_column="Código",
                             columns={"reference": "Processo", "title": "Título", "folder": "Pasta"})])
            db.commit()
        _, self.user, self.headers = make_member((), tenant_id=self.tenant)
        with installed.db() as db:
            membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == self.user))
            db.add_all([AccessGrant(tenant_id=self.tenant, membership_id=membership, role="operator", project_id=self.project,
                                    function_key=function) for function in ("controladoria", "conflitos")])
            db.commit()
        with installed.db() as db:
            self.principal = load_principal(db, self.user, self.tenant, 0)
            flow_runs.publish(db, self.principal, self.project, template_flows("oficios")["oficio_intake"])
            db.commit()
        connectors = product_connectors(pg_engine, lambda key, operator: self.workspace, provider_for)
        self.intake = IntakeWorker(pg_engine, SETTINGS, workspace_for=lambda key, operator: self.workspace,
                                   tenant_id=self.tenant)
        self.flows = FlowWorker(pg_engine, checkpointer, connectors=connectors, tenant_id=self.tenant)

    def db(self):
        return self.installed.db()

    def member(self, role: str):
        """Another member of the office with `role` (an access role or an operator function) on the project, as
        `(user id, headers, principal)`."""
        _, user, headers = self.make_member((), tenant_id=self.tenant)
        with self.db() as db:
            membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user))
            access = role in ACCESS_ROLES
            db.add(AccessGrant(tenant_id=self.tenant, membership_id=membership, role=role if access else "operator",
                               project_id=self.project, function_key=None if access else role))
            db.commit()
        with self.db() as db:
            return user, headers, load_principal(db, user, self.tenant, 0)

    # Arrivals

    def message(self, sample: str) -> None:
        sample = SAMPLES["messages"][sample]
        self.workspace.deliver(self.installed.mailboxes[0], subject=sample["subject"], text=sample["text"],
                               attachments=tuple(sample["attachments"]))

    def release(self, sample: str) -> None:
        row = SAMPLES["sheet_rows"][sample]
        rows = self.workspace.sheets[(self.intake_sheet, INTAKE_TAB)]
        rows.append([f"L{len(rows)}", row["reference"], row["party_name"], row["party_document"], row["summary"], "Liberado"])

    def existing_case(self, sample: str) -> int:
        case = SAMPLES["cases"][sample]
        with self.db() as db:
            row = Case(tenant_id=self.tenant, project_id=self.project, code=f"OF-2025-{sample[:12]}",
                       reference=case["reference"], title=sample, status="open")
            db.add(row)
            db.flush()
            db.add(Party(tenant_id=self.tenant, case_id=row.id, name=case["party_name"], name_key=name_key(case["party_name"]),
                         document=case["party_document"]))
            case_id = row.id
            db.commit()
        return case_id

    def push(self, mailbox: str) -> None:
        """The Gmail notification Pub/Sub would bring for the mailbox (needed once its first read is done)."""
        with self.db() as db:
            channels.accept(db, channels.GMAIL, mailbox, {"history_id": self.workspace.history_id}, None)
            db.commit()

    # Work

    def settle(self) -> None:
        """Let the workers run until neither has anything left to do."""
        for _ in range(50):
            if not (self.intake.tick() | self.flows.tick()):
                return
        raise AssertionError("the workers did not settle")

    def open_tasks(self, node: str) -> list[FlowTask]:
        with self.db() as db:
            return list(db.scalars(select(FlowTask).where(FlowTask.node == node, FlowTask.status == "open")))

    def decide_all(self, node: str, decision: str, principal=None) -> int:
        tasks = self.open_tasks(node)
        for task in tasks:
            with self.db() as db:
                flow_tasks.decide(db, principal or self.principal, task.id, decision, task.bound_digest)
                db.commit()
        self.settle()
        return len(tasks)

    # What happened

    def count(self, model, *where) -> int:
        with self.db() as db:
            return db.scalar(select(func.count()).select_from(model).where(*where))

    def register_rows(self) -> list[list[str]]:
        return self.workspace.sheets[(self.register_sheet, REGISTER_TAB)][1:]

    def case_folders(self) -> list[str]:
        return [i for i, item in self.workspace.drive.items() if CASE_PROPERTY in item["properties"]]

    def filed(self) -> list[str]:
        return [item["name"] for item in self.workspace.drive.values() if item["content"] is not None]


class OficioReader:
    """Reads the term from the last document in the prompt, as a model would, and cites it."""

    def __call__(self, key: str, model: str):
        class Provider:
            model_id = model

            def complete(self, request):
                source, page = re.findall(r"<<<SOURCE (doc:\d+) \S+ PAGE 1>>>\n(.*?)\n<<<END", request.prompt, re.S)[-1]
                term = re.search(r"prazo de (\d+ \w+(?: úteis)?)", page).group(1)
                cite = lambda name, value, excerpt: {"name": name, "value": value, "source": source, "page": 1,
                                                     "excerpt": excerpt}
                return Completion(json.dumps({"fields": [
                    cite("reference", REFERENCE, REFERENCE), cite("issuer", "Vara Cível", "Vara Cível"),
                    cite("request", "Informe", "Informe"), cite("response_term", term, f"prazo de {term}")]}), model, 50, 10)

            def check(self):
                pass

        return Provider()


def reading_office(pg_engine, make_member, key, checkpointer) -> Office:
    """An office whose model reads ofícios (`OficioReader`), with its key set."""
    office = Office(pg_engine, make_member, key, checkpointer, provider_for=OficioReader())
    with office.db() as db:
        model_calls.set_key(db, office.tenant, None, "k" * 39, "gemini-2.5-flash")
        db.commit()
    return office


def oficio_pdf(term: str) -> bytes:
    return make_pdf([f"Vara Cível\nProcesso {REFERENCE}\nInforme os dados no prazo de {term}."])


def arrive(office: Office, pdf: bytes, received_at: datetime) -> None:
    """An ofício about the sample process arrives by e-mail, and the workers settle."""
    message = office.workspace.deliver(office.installed.mailboxes[0], subject=f"Ofício - Processo {REFERENCE}",
                                       received_at=received_at, attachments=(f"oficio-{uuid.uuid4().hex[:6]}.pdf",))
    office.workspace.attachments[(message.message_id, "1")] = pdf
    office.push(office.installed.mailboxes[0])
    office.settle()
