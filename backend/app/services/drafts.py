"""Drafts of an answer (roadmap FC5 steps 5 to 7): prepared from the case, written in Google Docs, read into versions,
sent once approved, and followed by the template's providências.

**Prepare.** For an entry that is a message, the template's placeholders are resolved: the case code, a confirmed
deadline, or a field of the latest extraction found in the original. What has no source stays None, and the document
gets the template's marker in its place. The answer goes to the sender of the message, in its thread.

**Versions.** Each read of the document keeps its text with the digest of what would be sent (text, recipients and
subject). The approval binds that digest: the review shows the version it matches and its differences from the version
before.

**Sent.** By Gmail, with Gmail's message id; or by hand, as a person records when a send could not be confirmed.
Only then does the template's rule for the draft's class create its providências, once per send and rule.
"""

from __future__ import annotations

import difflib
import re
from datetime import datetime, timedelta, timezone
from email.utils import parseaddr
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..core.crypto.tokens import content_digest
from ..models import Case, Deadline, Draft, DraftVersion, Entry, Evidence, Extraction, FollowUp
from .audit import record_event

DOCS_URL = "https://docs.google.com/document/d/"
_DOCUMENT_ID = re.compile(r"^(?:https://docs\.google\.com/document/d/)?([A-Za-z0-9_-]{20,128})(?:[/?#].*)?$")


def _event(db: Session, draft: Draft, action: str, actor: int | None, details: dict | None = None) -> None:
    record_event(db, tenant_id=draft.tenant_id, actor_user_id=actor, action=f"draft.{action}", resource_type="draft",
                 resource_id=draft.id, case_id=draft.case_id, cause=f"run:{draft.run_id}", details=details or {})


def _located(db: Session, case_id: int) -> dict[str, str]:
    latest = db.scalar(select(Extraction.id).where(Extraction.case_id == case_id).order_by(Extraction.id.desc()).limit(1))
    if latest is None:
        return {}
    rows = db.scalars(select(Evidence).where(Evidence.extraction_id == latest, Evidence.located.is_(True)))
    return {row.field: row.value for row in rows}


def values_of(db: Session, case: Case, settings: dict[str, Any]) -> dict[str, str | None]:
    """Each placeholder's value, or None when nothing supports it."""
    config = settings["drafting"]
    fields = _located(db, case.id)
    deadlines = {d.kind: d.due_at for d in db.scalars(select(Deadline).where(Deadline.case_id == case.id,
                                                                            Deadline.status == "active"))}
    zone = ZoneInfo(settings["deadlines"]["timezone"])
    values: dict[str, str | None] = {}
    for name, source in config["placeholders"].items():
        kind, _, key = source.partition(".")
        if kind == "case":
            values[name] = str(getattr(case, key))
        elif kind == "field":
            values[name] = fields.get(key)
        else:
            due = deadlines.get(key)
            values[name] = due.astimezone(zone).strftime(config["date_format"]) if due else None
    return values


def filled(settings: dict[str, Any], fields: dict[str, str | None]) -> dict[str, str]:
    """The text that replaces each placeholder: the value, or the marker of a field without source."""
    marker = settings["drafting"]["unsourced_marker"]
    return {name: value if value is not None else marker.format(name=name) for name, value in fields.items()}


def has_markers(settings: dict[str, Any], text: str) -> bool:
    """True while the text still holds a marker of a field without source."""
    return settings["drafting"]["unsourced_marker"].split("{", 1)[0] in text


def prepare(db: Session, entry: Entry, settings: dict[str, Any], run_id: int, simulated: bool) -> Draft | None:
    """The run's draft, prepared once; None for an entry that is not a message (nothing to answer)."""
    existing = db.scalar(select(Draft).where(Draft.run_id == run_id))
    if existing is not None or entry.source != "gmail":
        return existing
    case = db.get(Case, entry.case_id)
    config = settings["drafting"]
    address = parseaddr(entry.sender or "")[1]
    draft = Draft(tenant_id=entry.tenant_id, case_id=case.id, entry_id=entry.id, run_id=run_id,
                  message_class=config["message_class"], simulated=simulated, fields=values_of(db, case, settings),
                  recipients=[address] if address else [], subject=config["subject"].format(subject=entry.subject or "")[:998],
                  thread_key=entry.thread_key)
    db.add(draft)
    db.flush()
    _event(db, draft, "prepared", None, {"unsourced": sorted(k for k, v in draft.fields.items() if v is None)})
    return draft


def document_id_of(link: str) -> str | None:
    """The document id of a Google Docs link (or of a bare id); None when it is neither."""
    match = _DOCUMENT_ID.match(link.strip())
    return match.group(1) if match else None


def link_document(db: Session, draft: Draft, actor: int, document_id: str) -> None:
    """A document a person wrote stands for the draft (H10). The caller commits."""
    draft.document_id, draft.manual, draft.written_by = document_id, True, actor
    db.flush()
    _event(db, draft, "linked", actor)


def set_recipients(db: Session, draft: Draft, actor: int, recipients: list[str]) -> None:
    draft.recipients = recipients
    db.flush()
    _event(db, draft, "recipients_set", actor, {"recipients": len(recipients)})


def sent_digest(draft: Draft, text: str) -> str:
    """The digest of what would be sent: the document's text, the recipients and the subject."""
    return content_digest({"text": text, "recipients": list(draft.recipients), "subject": draft.subject})


def record_version(db: Session, draft: Draft, revision_id: str | None, text: str) -> DraftVersion:
    """Keep the text as read, once per distinct content."""
    digest = sent_digest(draft, text)
    db.execute(insert(DraftVersion).values(tenant_id=draft.tenant_id, draft_id=draft.id, revision_id=revision_id,
                                           digest=digest, text=text, created_at=datetime.now(timezone.utc))
               .on_conflict_do_nothing(constraint="uq_draft_versions_digest"))
    return db.scalar(select(DraftVersion).where(DraftVersion.draft_id == draft.id, DraftVersion.digest == digest))


def mark_sent(db: Session, draft: Draft, by: str, reference: str | None, now: datetime, actor: int | None = None) -> None:
    if draft.status == "sent":
        return
    draft.status, draft.sent_by, draft.sent_reference, draft.sent_at = "sent", by, reference, now
    db.flush()
    _event(db, draft, "sent" if by == "gmail" else "sent_by_hand", actor, {"reference": reference})


def create_follow_ups(db: Session, draft: Draft, settings: dict[str, Any], now: datetime) -> int:
    """The providências of the template's rules for the draft's class, once per send and rule. The caller commits."""
    rules = [r for r in settings.get("follow_ups", []) if r["message_class"] == draft.message_class]
    for rule in rules:
        db.execute(insert(FollowUp).values(tenant_id=draft.tenant_id, case_id=draft.case_id, draft_id=draft.id,
                                           rule=rule["rule"], title=rule["title"], role=rule["role"],
                                           due_at=now + timedelta(days=rule["due_days"]), status="open",
                                           manual=draft.sent_by == "manual", created_at=now)
                   .on_conflict_do_nothing(constraint="uq_follow_ups_rule"))
    db.flush()
    _event(db, draft, "follow_ups_created", None, {"rules": [r["rule"] for r in rules]})
    return len(rules)


def differences(before: str, after: str) -> list[dict[str, str]]:
    """Line by line: what stayed (`same`), what was taken out (`removed`) and what was put in (`added`)."""
    lines = []
    for line in difflib.ndiff(before.splitlines(), after.splitlines()):
        tag = {"  ": "same", "- ": "removed", "+ ": "added"}.get(line[:2])
        if tag:
            lines.append({"change": tag, "text": line[2:]})
    return lines
