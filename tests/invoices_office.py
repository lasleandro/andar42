"""An office of the "Contas a pagar" template (roadmap ON7), for the proof that a second template needs no platform
change: its two flows published, a Workspace connection with a payments spreadsheet as its register, Google as the
in-memory workspace, and a model that reads synthetic invoices. Three members: the reviewer (conferente), the first
approver (financeiro) and the second (diretoria). The workers run when `settle()` is called."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update

from backend.app.config import Settings
from backend.app.connectors.model import Completion
from backend.app.core.access import load_principal
from backend.app.flow_worker import FlowWorker
from backend.app.intake_worker import IntakeWorker
from backend.app.models import AccessGrant, Connection, FlowTask, Project, SheetBinding, TenantMembership
from backend.app.services import flow_runs, flow_tasks, model_calls
from backend.app.services.intake_actions import product_connectors
from backend.app.services.templates import template_flows
from fake_workspace import FakeWorkspace
from pdf_samples import make_pdf
from workspace_tenant import Installed

TEMPLATE = "contas_a_pagar"
PAYMENTS_TAB = "Pagamentos"
PAYMENTS_HEADER = ["Número", "CNPJ", "Fornecedor", "Valor", "Vencimento"]
COLUMNS = {"number": "Número", "supplier_tax_id": "CNPJ", "supplier_name": "Fornecedor", "amount": "Valor",
           "due_on": "Vencimento"}
SETTINGS = Settings(_env_file=None, pg_local_user="u", pg_local_password="p", pubsub_topic="projects/p/topics/gmail")
#: The synthetic invoice's lines, as the PDF shows them; the reader cites them.
INVOICE = {"number": "NF-1234", "supplier_tax_id": "12.345.678/0001-90", "supplier_name": "Papelaria Alfa Ltda",
           "amount": "7500.00", "due_on": "2026-01-15"}


def invoice_pdf(values: dict[str, str]) -> bytes:
    return make_pdf(["Nota fiscal " + values["number"] + "\nEmitente: " + values["supplier_name"] + "\nCNPJ: "
                     + values["supplier_tax_id"] + "\nValor total: " + values["amount"] + "\nVencimento: "
                     + values["due_on"]])


class InvoiceReader:
    """Reads the invoice's lines from the last document in the prompt, as a model would, and cites each one."""

    def __call__(self, key: str, model: str):
        class Provider:
            model_id = model

            def complete(self, request):
                source, page = re.findall(r"<<<SOURCE (doc:\d+) \S+ PAGE 1>>>\n(.*?)\n<<<END", request.prompt, re.S)[-1]
                found = {"number": r"Nota fiscal (\S+)", "supplier_name": r"Emitente: (.+)", "supplier_tax_id": r"CNPJ: (\S+)",
                         "amount": r"Valor total: (\S+)", "due_on": r"Vencimento: (\S+)"}
                fields = []
                for name, pattern in found.items():
                    match = re.search(pattern, page)
                    if match:
                        fields.append({"name": name, "value": match.group(1).strip(), "source": source, "page": 1,
                                       "excerpt": match.group(0).strip()})
                return Completion(json.dumps({"fields": fields}), model, 50, 10)

            def check(self):
                pass

        return Provider()


class InvoicesOffice:
    def __init__(self, pg_engine, make_member, key, checkpointer, mode="live"):
        self.installed = installed = Installed(pg_engine, make_member, key=key)
        self.tenant, self.project = installed.tenant, installed.project
        self.make_member = make_member
        self.workspace = FakeWorkspace()
        self.payments_sheet = f"{installed.sheet}-payments"
        self.workspace.sheets[(self.payments_sheet, PAYMENTS_TAB)] = [list(PAYMENTS_HEADER)]
        with installed.db() as db:
            db.execute(update(Project).values(template_key=TEMPLATE, project_key="contas", name="Contas a pagar",
                                              settings={"drive_root_folder_id": "root", "mode": mode}))
            db.execute(update(Connection).values(checked_at=datetime.now(timezone.utc)))
            db.add(SheetBinding(tenant_id=self.tenant, project_id=self.project, connection_id=installed.connection,
                                purpose="register", spreadsheet_id=self.payments_sheet, tab=PAYMENTS_TAB,
                                key_column="Número", columns=COLUMNS))
            model_calls.set_key(db, self.tenant, None, "k" * 39, "gemini-2.5-flash")
            db.commit()
        self.people = {function: self.member(function) for function in ("conferente", "financeiro", "diretoria")}
        with installed.db() as db:
            for text in template_flows(TEMPLATE).values():
                flow_runs.publish(db, self.people["conferente"][2], self.project, text)
            db.commit()
        connectors = product_connectors(pg_engine, lambda key, operator: self.workspace, InvoiceReader())
        self.intake = IntakeWorker(pg_engine, SETTINGS, workspace_for=lambda key, operator: self.workspace,
                                   tenant_id=self.tenant)
        self.flows = FlowWorker(pg_engine, checkpointer, connectors=connectors, tenant_id=self.tenant)

    def db(self):
        return self.installed.db()

    def member(self, function: str):
        """A member holding the operator `function` on the project, as `(user id, headers, principal)`."""
        _, user, headers = self.make_member((), tenant_id=self.tenant)
        with self.db() as db:
            membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user))
            db.add(AccessGrant(tenant_id=self.tenant, membership_id=membership, role="operator", project_id=self.project,
                               function_key=function))
            db.commit()
        with self.db() as db:
            return user, headers, load_principal(db, user, self.tenant, 0)

    def arrive(self, values: dict[str, str]) -> None:
        """The invoice arrives by e-mail, and the workers settle."""
        mailbox = self.installed.mailboxes[0]
        message = self.workspace.deliver(mailbox, subject=f"Nota fiscal {values['number']}", text="Segue a nota.",
                                         attachments=(f"nota-{uuid.uuid4().hex[:6]}.pdf",))
        self.workspace.attachments[(message.message_id, "1")] = invoice_pdf(values)
        self.settle()
        self.push(mailbox)
        self.settle()

    def push(self, mailbox: str) -> None:
        from backend.app.services import channels

        with self.db() as db:
            channels.accept(db, channels.GMAIL, mailbox, {"history_id": self.workspace.history_id}, None)
            db.commit()

    def settle(self) -> None:
        for _ in range(50):
            if not (self.intake.tick() | self.flows.tick()):
                return
        raise AssertionError("the workers did not settle")

    def open_task(self, node: str) -> FlowTask:
        with self.db() as db:
            return db.scalars(select(FlowTask).where(FlowTask.node == node, FlowTask.status == "open")).one()

    def decide(self, node: str, decision: str, function: str) -> None:
        task = self.open_task(node)
        with self.db() as db:
            flow_tasks.decide(db, self.people[function][2], task.id, decision, task.bound_digest)
            db.commit()
        self.settle()

    def payment_rows(self) -> list[list[str]]:
        return self.workspace.sheets[(self.payments_sheet, PAYMENTS_TAB)][1:]
