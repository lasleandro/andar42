"""Linking an entry to a case (roadmap FC4 step 6; H01, H02).

The reference (a process number) comes from the entry's `reference` field or, for a message, from its subject and
text, with the template's pattern. One case of the project with that reference: the link is confirmed. More than one:
doubtful. None, but a party the entry names is already on a case: doubtful, whatever the documents say, since a name
does not tell two people apart (homonyms, H02). Otherwise: a new case.

A new case is reserved under a lock on its reference, so a message and a spreadsheet row about the same process,
cleared at the same moment, open one case: the second finds the first (H01).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import Case, Entry, FlowRun, Party
from .cases import reserve_case

#: First key of the transaction lock that serializes the reservations of one reference.
REFERENCE_LOCK_CLASS = 4246


@dataclass(frozen=True)
class Link:
    outcome: Literal["confirmed", "new", "doubtful"]
    case_id: int | None
    reference: str | None


def link_entry(db: Session, entry: Entry, case_id: int) -> None:
    """The entry is about the case: so are the runs started on it that have no case yet (roadmap ON5)."""
    entry.case_id = case_id
    db.query(FlowRun).filter(FlowRun.project_id == entry.project_id, FlowRun.case_id.is_(None),
                             FlowRun.inputs["inputs.entry"].as_string() == str(entry.id)).update(
        {FlowRun.case_id: case_id}, synchronize_session=False)


def name_key(name: str) -> str:
    """A name in lower case, without accents and extra spaces."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return " ".join(plain.lower().split())[:255]


def entry_reference(entry: Entry, pattern: str) -> str | None:
    given = (entry.fields or {}).get("reference", "").strip()
    if given:
        return given[:255]
    found = re.search(pattern, f"{entry.subject or ''}\n{entry.body_text or ''}")
    return found.group(0) if found else None


def propose_link(db: Session, entry: Entry, pattern: str) -> Link:
    reference = entry_reference(entry, pattern)
    if reference:
        cases = db.scalars(select(Case.id).where(Case.project_id == entry.project_id, Case.reference == reference)).all()
        if len(cases) == 1:
            return Link("confirmed", cases[0], reference)
        if cases:
            return Link("doubtful", None, reference)
    party = (entry.fields or {}).get("party_name", "").strip()
    if party and db.scalar(select(Party.id).join(Case, Case.id == Party.case_id).where(
            Case.project_id == entry.project_id, Party.name_key == name_key(party)).limit(1)) is not None:
        return Link("doubtful", None, reference)
    return Link("new", None, reference)


def reserve_for_entry(db: Session, entry: Entry, *, pattern: str, prefix: str, simulated: bool, cause: str) -> Case:
    """The entry's case: the one it is linked to, the one already reserved for its reference, or a new one with the
    parties the entry names. The caller commits (the reference lock is held until then)."""
    if entry.case_id is not None:
        return db.get(Case, entry.case_id)
    reference = entry_reference(entry, pattern)
    case = None
    if reference:
        db.execute(text("SELECT pg_advisory_xact_lock(:k, hashtext(:key))"),
                   {"k": REFERENCE_LOCK_CLASS, "key": f"{entry.project_id}:{reference}"})
        case = db.scalars(select(Case).where(Case.project_id == entry.project_id, Case.reference == reference)
                          .order_by(Case.id).limit(1)).first()
    if case is None:
        fields = entry.fields or {}
        title = entry.subject or fields.get("summary") or reference or "Entrada"
        case = reserve_case(db, tenant_id=entry.tenant_id, project_id=entry.project_id, title=title, prefix=prefix,
                            reference=reference, simulated=simulated, cause=cause)
        if fields.get("party_name", "").strip():
            db.add(Party(tenant_id=entry.tenant_id, case_id=case.id, name=fields["party_name"].strip()[:255],
                         name_key=name_key(fields["party_name"]), document=(fields.get("party_document") or None)))
    link_entry(db, entry, case.id)
    return case
