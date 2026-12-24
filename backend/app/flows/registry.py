"""What the product offers to flows, and what a project has connected.

A flow whose capability needs a kind of connection the project does not have cannot be published (H17: a missing
connection blocks publication).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Connection, FlowVersion, Project
from ..services.templates import template_ontology, template_policies, template_ref
from .catalog import INTERNAL, MODEL_SYSTEM, WORKSPACE, Capability, Catalog, Touch
from .definition import FlowDefinition
from .object_capabilities import OBJECT_CAPABILITIES

_ENTRY = {"entry": "ref<entry>"}
_CASE = {"case": "ref<case>"}
_DRAFT = {"draft": "ref<draft>"}
#: A write to the platform's own records (entries, cases, deadlines, drafts, follow-ups).
_RECORDS = (Touch("andar42"),)

#: The generic capabilities on declared objects (roadmap ON3, `flows/object_capabilities.py`), and the capabilities of
#: the ofícios flow (FC4, FC5); their connectors are `services/object_actions.py`, `services/intake_actions.py` and
#: `services/answer_actions.py`. Each says, with a generic verb and object, what it does in the office's events (EV1), and where it acts (RA0).
PRODUCT_CATALOG = Catalog(capabilities=OBJECT_CAPABILITIES | {
    "entry.propose_link": Capability(INTERNAL, _ENTRY, {"link": "text", "case": "ref<case>"}, verb="proposed", object="case", touches=(Touch("andar42", "read"),)),
    "case.reserve": Capability(INTERNAL, _ENTRY, _CASE, verb="created", object="case", touches=_RECORDS),
    "entry.attach": Capability(INTERNAL, _ENTRY, _CASE, verb="linked", object="entry", touches=_RECORDS),
    "case.open": Capability(INTERNAL, _ENTRY, _CASE, verb="opened", object="case", touches=_RECORDS),
    "entry.block": Capability(INTERNAL, _ENTRY, verb="cancelled", object="entry", touches=_RECORDS),
    "entry.discard": Capability(INTERNAL, _ENTRY, verb="cancelled", object="entry", touches=_RECORDS),
    "drive.file_case": Capability(WORKSPACE, _ENTRY, {"folder": "external"}, verb="stored", object="document", touches=(Touch("drive"),)),
    "sheet.register_case": Capability(WORKSPACE, _ENTRY, verb="recorded", object="case", touches=(Touch("sheets"),)),
    "case.extract": Capability(WORKSPACE, _ENTRY, {"outcome": "text", "extraction": "external"}, reads=True, verb="extracted", object="document", touches=(Touch("drive", "read"), Touch(MODEL_SYSTEM, "read"))),
    "deadline.suggest": Capability(INTERNAL, _ENTRY, {"status": "text"}, verb="proposed", object="deadline", touches=_RECORDS),
    "alert.urgent": Capability(INTERNAL, _ENTRY, {}, verb="escalated", object="alert", touches=_RECORDS),
    "draft.prepare": Capability(INTERNAL, _ENTRY, {"draft": "ref<draft>", "status": "text"}, verb="created", object="document", touches=_RECORDS),
    "draft.write": Capability(WORKSPACE, _DRAFT, verb="produced", object="document", touches=(Touch("docs"),)),
    "draft.check": Capability(WORKSPACE, _DRAFT, {"status": "text"}, reads=True, verb="validated", object="document", touches=(Touch("docs", "read"),)),
    "mail.send_approved": Capability(WORKSPACE, _DRAFT, {"message": "ref<message>"}, protected=True, verb="sent", object="message", touches=(Touch("gmail"),)),
    "mail.confirm_sent": Capability(WORKSPACE, _DRAFT, {"status": "text"}, reads=True, verb="confirmed", object="message", touches=(Touch("gmail", "read"),)),
    "mail.record_manual": Capability(INTERNAL, _DRAFT, verb="recorded", object="message", touches=_RECORDS),
    "followup.create": Capability(INTERNAL, _DRAFT, {"count": "number"}, verb="created", object="case", touches=_RECORDS),
    "deadline.activate": Capability(INTERNAL, _ENTRY, {"status": "text"}, verb="updated", object="deadline", touches=_RECORDS),
})


def project_connections(db: Session, project_id: int) -> set[str]:
    """The kinds of connection the project has (for example `google_workspace`), and the platform's own."""
    return {INTERNAL} | {kind for (kind,) in db.query(Connection.kind).filter(Connection.project_id == project_id)}


def project_catalog(db: Session, project_id: int, base: Catalog = PRODUCT_CATALOG) -> Catalog:
    """The base catalog with the project's published versions, which its flows may run as subflows, the library
    flows its template versions hold (roadmap MS6), the types and policies its template declares, and the roles its
    room seats (roadmap ON2, ON4)."""
    versions = db.query(FlowVersion).filter(FlowVersion.project_id == project_id).all()
    flows = {(v.flow_key, v.version): FlowDefinition.model_validate(v.definition) for v in versions}
    project = db.get(Project, project_id)
    if project is None:
        return Catalog(capabilities=base.capabilities, functions=base.functions, flows=flows, ontology=base.ontology,
                       policies=base.policies, seated=base.seated)
    from ..services.installation import history  # the services import the flow layer
    from ..services.stations import seat_roles
    from ..services.templates import library_flows

    # the library flows copied into every version the project installed: a run stays on its version after an upgrade
    installed = {template_ref(project)} | {(project.template_key, step["to"]) for step in history(project)
                                           if step.get("to")}
    for reference in installed:
        flows |= library_flows(reference)
    return Catalog(capabilities=base.capabilities, functions=base.functions, flows=flows,
                   ontology=template_ontology(template_ref(project)), policies=template_policies(template_ref(project)),
                   seated=frozenset(seat_roles(project)) or None)
