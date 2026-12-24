"""The platform's templates (`/api/v1/platform/templates`, roadmaps WB0 step 4 and WB1), for Kognita's platform
operators only.

Operators list templates and their versions, create a template (with a first draft made of the starter parts), start
a draft from a version, publish a draft (checked as a whole first) and set who may install a template (public, or
private to one tenant: D-WB3). The editor reads a draft, saves one file at a time with the revision it read
(`If-Match`; a stale one answers 409 with the current revision), stores its layout apart, reads its problems after
each change, and reads its palette (`services/builder_catalog.py`).

Anyone else gets 404, as on every console route. Writes check CSRF, are rate-limited (a draft's saves in a bucket of
their own, as the editor saves as the operator works) and go to the platform's events. Bodies are built before the
commit: the transaction's operator binding ends with it.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..services import builder_catalog, sandbox, template_diff, template_drafts, template_store
from ..services.csrf import require_csrf_header
from ..services.rate_limit import check_rate_limit
from ..services.template_store import TemplateRefused
from ..services.templates import from_files
from .platform import DEFAULT_PAGE, MAX_PAGE, operator_write, platform_operator

router = APIRouter(prefix="/api/v1/platform/templates", tags=["platform"])

DRAFT_SAVES_PER_MINUTE = 120
_DRAFT_BUCKETS: dict = {}

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,62}$")]
Version = Annotated[str, StringConstraints(pattern=r"^[0-9]{1,9}$")]

_REFUSALS = {
    "invalid": (status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, "Check the key, the name and the audience."),
    "conflict": (status.HTTP_409_CONFLICT, error_codes.CONFLICT, "That conflicts with what is stored."),
    "not_found": (status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Not found."),
    "problems": (status.HTTP_422_UNPROCESSABLE_CONTENT, error_codes.TEMPLATE_INVALID,
                 "The version breaks the publication rules."),
    "stale": (status.HTTP_409_CONFLICT, error_codes.TEMPLATE_DRAFT_STALE, "The draft changed since it was read."),
}


def refused(refusal: TemplateRefused, **extra) -> HTTPException:
    """The answer to a refusal, with its problems (rule, node, detail, file) when it has them."""
    code, error, message = _REFUSALS[refusal.reason]
    return HTTPException(status_code=code, detail={"code": error, "message": message, "problems": refusal.problems,
                                                   **extra})


class TemplateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Key
    name: str = Field(min_length=1, max_length=255)
    visibility: Literal["public", "private"] = "private"
    for_tenant_id: int | None = Field(default=None, ge=1)


class DraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    from_version: Version


class PublishIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: What changed, for the tenants who install it.
    notes: str = Field(min_length=1, max_length=2000)


class AudienceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    visibility: Literal["public", "private"]
    for_tenant_id: int | None = Field(default=None, ge=1)


@router.get("")
def list_templates(after: Key | None = None, limit: int = Query(DEFAULT_PAGE, ge=1, le=MAX_PAGE),
                   principal: Principal = Depends(platform_operator), db: Session = Depends(get_db)) -> dict:
    page, cursor = template_store.list_templates(db, limit, after)
    return {"data": page, "next_cursor": cursor}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_template(body: TemplateIn, principal: Principal = Depends(operator_write), db: Session = Depends(get_db)) -> dict:
    try:
        stored, draft = template_store.create_template(db, key=body.key, name=body.name, visibility=body.visibility,
                                                       for_tenant_id=body.for_tenant_id, actor_user_id=principal.user_id)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    answer = {"data": template_store.template_body(stored, [draft])}
    db.commit()
    return answer


@router.get("/{key}")
def get_template(key: Key, principal: Principal = Depends(platform_operator), db: Session = Depends(get_db)) -> dict:
    try:
        stored = template_store.stored_template(db, key)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    return {"data": template_store.template_body(stored, template_store.versions_of(db, key))}


@router.post("/{key}/drafts", status_code=status.HTTP_201_CREATED)
def start_draft(key: Key, body: DraftIn, principal: Principal = Depends(operator_write), db: Session = Depends(get_db)) -> dict:
    """A draft of the next version from a stored one; a template has one draft at a time."""
    try:
        draft = template_store.start_draft(db, key, body.from_version, principal.user_id)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    answer = {"data": template_store.version_body(draft)}
    db.commit()
    return answer


@router.post("/{key}/versions/{version}/publish")
def publish(key: Key, version: Version, body: PublishIn, principal: Principal = Depends(operator_write),
            db: Session = Depends(get_db)) -> dict:
    """Freeze a draft as a version, after checking it as a whole; 422 lists every problem and it stays a draft."""
    try:
        published = template_store.publish(db, key, version, body.notes, principal.user_id)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    answer = {"data": template_store.version_body(published)}
    db.commit()
    return answer


@router.put("/{key}/audience")
def set_audience(key: Key, body: AudienceIn, principal: Principal = Depends(operator_write),
                 db: Session = Depends(get_db)) -> dict:
    """Public, or private to the tenant it was built for."""
    try:
        stored = template_store.set_audience(db, key, body.visibility, body.for_tenant_id, principal.user_id)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    answer = {"data": template_store.template_body(stored, template_store.versions_of(db, key))}
    db.commit()
    return answer


# ── The editor's API (roadmap WB1) ───────────────────────────────────────────


def draft_write(request: Request, principal: Principal = Depends(platform_operator)) -> Principal:
    require_csrf_header(request)
    check_rate_limit(_DRAFT_BUCKETS, principal.user_id, max_requests=DRAFT_SAVES_PER_MINUTE, window_seconds=60)
    return principal


def _revision(if_match: str | None) -> int:
    """The draft revision an edit was made from, as `If-Match` names it (quoted or not)."""
    value = (if_match or "").strip().strip('"')
    if not value.isdigit():
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED,
                        "Name the draft's revision in If-Match.")
    return int(value)


def _draft_refused(db: Session, refusal: TemplateRefused, key: str, version: str) -> HTTPException:
    if refusal.reason != "stale":
        return refused(refusal)
    return refused(refusal, revision=template_store.stored_version(db, key, version).revision)


class FileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: The file as YAML text (the text view), or
    text: str | None = Field(default=None, max_length=template_drafts.MAX_TEXT)
    #: as content (the canvas and the forms), written back as YAML.
    content: dict[str, Any] | None = None


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: float
    y: float


class LayoutIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    positions: dict[Annotated[str, StringConstraints(max_length=63)], Point] = Field(
        max_length=template_drafts.MAX_NODES)


@router.get("/{key}/drafts/{version}")
def read_draft(key: Key, version: Version, principal: Principal = Depends(platform_operator),
               db: Session = Depends(get_db)) -> dict:
    """The draft's files (each as text and as content), its layout and its revision."""
    try:
        return {"data": template_drafts.draft_body(template_drafts.draft(db, key, version))}
    except TemplateRefused as refusal:
        raise refused(refusal) from None


@router.put("/{key}/drafts/{version}/files/{path:path}")
def save_file(key: Key, version: Version, path: str, body: FileIn, if_match: str | None = Header(default=None),
              principal: Principal = Depends(draft_write), db: Session = Depends(get_db)) -> dict:
    """Replace or add one file, made from the revision in If-Match; answers the new revision and the file."""
    revision = _revision(if_match)
    try:
        saved = template_drafts.save_file(db, key, version, path, revision, text=body.text, content=body.content,
                                          actor_user_id=principal.user_id)
    except TemplateRefused as refusal:
        raise _draft_refused(db, refusal, key, version) from None
    text = saved.bundle["files"][path]
    answer = {"data": {"revision": saved.revision, "path": path, "text": text,
                       "content": template_drafts.draft_body(saved)["files"][path]["content"]}}
    db.commit()
    return answer


@router.delete("/{key}/drafts/{version}/files/{path:path}")
def remove_file(key: Key, version: Version, path: str, if_match: str | None = Header(default=None),
                principal: Principal = Depends(draft_write), db: Session = Depends(get_db)) -> dict:
    """Remove a flow or a sample, made from the revision in If-Match."""
    revision = _revision(if_match)
    try:
        saved = template_drafts.remove_file(db, key, version, path, revision, principal.user_id)
    except TemplateRefused as refusal:
        raise _draft_refused(db, refusal, key, version) from None
    answer = {"data": {"revision": saved.revision}}
    db.commit()
    return answer


@router.put("/{key}/drafts/{version}/layout/{flow}")
def set_layout(key: Key, version: Version, flow: Key, body: LayoutIn, principal: Principal = Depends(draft_write),
               db: Session = Depends(get_db)) -> dict:
    """Where a flow's nodes are drawn; neither the files nor the revision change."""
    positions = {node: point.model_dump() for node, point in body.positions.items()}
    try:
        saved = template_drafts.set_layout(db, key, version, flow, positions)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    answer = {"data": {"flow": flow, "positions": saved.layout[flow], "revision": saved.revision}}
    db.commit()
    return answer


@router.get("/{key}/drafts/{version}/problems")
def draft_problems(key: Key, version: Version, principal: Principal = Depends(platform_operator),
                   db: Session = Depends(get_db)) -> dict:
    """What keeps the draft from being published, and the values each node may read; read after every change."""
    try:
        return {"data": template_drafts.check(template_drafts.draft(db, key, version))}
    except TemplateRefused as refusal:
        raise refused(refusal) from None


@router.get("/{key}/drafts/{version}/catalog")
def draft_catalog(key: Key, version: Version, principal: Principal = Depends(platform_operator),
                  db: Session = Depends(get_db)) -> dict:
    """The palette: node types, capabilities, functions, subflows, types and roles the draft's flows can use."""
    try:
        found = template_drafts.draft(db, key, version)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    template = from_files(dict(found.bundle["files"]))
    try:
        catalog, _, _ = template_store.version_catalog(template)
    except ValueError:  # the draft's types or policies do not parse: its problems say why
        raise api_error(status.HTTP_422_UNPROCESSABLE_CONTENT, error_codes.TEMPLATE_INVALID,
                        "Fix the draft's types and policies first.") from None
    return {"data": builder_catalog.palette(template, catalog, template_store.published_libraries(db))}


# ── Compare and simulate (roadmap WB4 steps 1 and 2) ────────────────────────

sandbox_router = APIRouter(prefix="/api/v1/platform/sandbox", tags=["platform"])

InputValue = int | float | bool | Annotated[str, StringConstraints(max_length=500)]


@router.get("/{key}/compare")
def compare(key: Key, before: Version = Query(alias="from"), after: Version = Query(alias="to"),
            principal: Principal = Depends(platform_operator), db: Session = Depends(get_db)) -> dict:
    """What changed from one version (or draft) of the template to another, flow by flow."""
    try:
        old, new = (template_store.stored_version(db, key, v) for v in (before, after))
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    return {"data": template_diff.compare(dict(old.bundle["files"]), dict(new.bundle["files"]))}


class SimulateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    flow: Key
    #: The flow's plain inputs (text, number, flag, date, money).
    inputs: dict[Annotated[str, StringConstraints(max_length=63)], InputValue] = Field(default_factory=dict,
                                                                                       max_length=50)
    #: The fields of the entry a `ref<entry>` input starts from: a sample's row.
    entry: dict[Annotated[str, StringConstraints(max_length=63)], InputValue] = Field(default_factory=dict,
                                                                                      max_length=50)


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*$", max_length=63)]
    digest: str = Field(min_length=1, max_length=64)


@router.post("/{key}/drafts/{version}/simulate", status_code=status.HTTP_201_CREATED)
def simulate(key: Key, version: Version, body: SimulateIn, principal: Principal = Depends(operator_write),
             db: Session = Depends(get_db)) -> dict:
    """A simulated run of one of the draft's flows in the platform's sandbox: nothing is called."""
    try:
        run = sandbox.simulate(db, principal.user_id, key, version, body.flow, body.inputs, body.entry)
        answer = {"data": sandbox.run_view(db, run.id)}
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    db.commit()
    return answer


@sandbox_router.get("/runs/{run_id}")
def sandbox_run(run_id: int, principal: Principal = Depends(platform_operator), db: Session = Depends(get_db)) -> dict:
    """A sandbox run's path, tasks and intended effects."""
    try:
        return {"data": sandbox.run_view(db, run_id)}
    except TemplateRefused as refusal:
        raise refused(refusal) from None


@sandbox_router.post("/tasks/{task_id}/decision")
def sandbox_decide(task_id: int, body: DecisionIn, principal: Principal = Depends(operator_write),
                   db: Session = Depends(get_db)) -> dict:
    """Decide a sandbox run's task; the worker moves the run on."""
    try:
        task = sandbox.decide(db, principal.user_id, task_id, body.decision, body.digest)
        answer = {"data": {"task_id": task.id, "decision": task.decision}}
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    db.commit()
    return answer
