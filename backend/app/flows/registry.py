"""What the product offers to flows, and what a project has connected.

A flow whose capability needs a kind of connection the project does not have cannot be published (H17: a missing
connection blocks publication).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Connection, FlowVersion
from .catalog import INTERNAL, Capability, Catalog
from .definition import FlowDefinition

WORKSPACE = "google_workspace"
_ENTRY = {"entry": "reference"}
_CASE = {"case": "reference"}
_DRAFT = {"draft": "reference"}

#: The capabilities of the ofícios flow (FC4, FC5); their connectors are `services/intake_actions.py` and
#: `services/answer_actions.py`.
PRODUCT_CATALOG = Catalog(capabilities={
    "entry.propose_link": Capability(INTERNAL, _ENTRY, {"link": "text", "case": "reference"}),
    "case.reserve": Capability(INTERNAL, _ENTRY, _CASE),
    "entry.attach": Capability(INTERNAL, _ENTRY, _CASE),
    "case.open": Capability(INTERNAL, _ENTRY, _CASE),
    "entry.block": Capability(INTERNAL, _ENTRY),
    "entry.discard": Capability(INTERNAL, _ENTRY),
    "drive.file_case": Capability(WORKSPACE, _ENTRY, {"folder": "reference"}),
    "sheet.register_case": Capability(WORKSPACE, _ENTRY),
    "case.extract": Capability(WORKSPACE, _ENTRY, {"outcome": "text", "extraction": "reference"}, reads=True),
    "deadline.suggest": Capability(INTERNAL, _ENTRY, {"status": "text"}),
    "alert.urgent": Capability(INTERNAL, _ENTRY, {}),
    "draft.prepare": Capability(INTERNAL, _ENTRY, {"draft": "reference", "status": "text"}),
    "draft.write": Capability(WORKSPACE, _DRAFT),
    "draft.check": Capability(WORKSPACE, _DRAFT, {"status": "text"}, reads=True),
    "mail.send_approved": Capability(WORKSPACE, _DRAFT, {"message": "reference"}, protected=True),
    "mail.confirm_sent": Capability(WORKSPACE, _DRAFT, {"status": "text"}, reads=True),
    "mail.record_manual": Capability(INTERNAL, _DRAFT),
    "followup.create": Capability(INTERNAL, _DRAFT, {"count": "number"}),
    "deadline.activate": Capability(INTERNAL, _ENTRY, {"status": "text"}),
})


def project_connections(db: Session, project_id: int) -> set[str]:
    """The kinds of connection the project has (for example `google_workspace`), and the platform's own."""
    return {INTERNAL} | {kind for (kind,) in db.query(Connection.kind).filter(Connection.project_id == project_id)}


def project_catalog(db: Session, project_id: int, base: Catalog = PRODUCT_CATALOG) -> Catalog:
    """The base catalog with the project's published versions, which its flows may run as subflows."""
    versions = db.query(FlowVersion).filter(FlowVersion.project_id == project_id).all()
    flows = {(v.flow_key, v.version): FlowDefinition.model_validate(v.definition) for v in versions}
    return Catalog(capabilities=base.capabilities, functions=base.functions, flows=flows)
