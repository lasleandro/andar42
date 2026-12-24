"""A template's settings (`template.yaml`): the shape of each section the runtime reads, and the sections each
capability reads, so a version whose steps need a section it lacks, or holds one the runtime cannot read, stays a
draft instead of failing when a case reaches that step.

The shapes follow what the services read: `intake_actions` (link, case_prefix, folders), `extraction`, `deadlines`
and `calendar` (deadlines), `alerts`, `drafts` and `answer_actions` (drafting, follow_ups), `indicator_catalog`
(indicators) and the assistant's tools (assistant_fields). A key no service reads is refused, so a misspelt one shows.
"""

from __future__ import annotations

import re
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from ..flows.definition import ConnectorCall, FlowDefinition, Key
from .indicator_catalog import BindingInvalid, parse_bindings

#: The sections (a dotted path for a key inside one) each capability reads when it runs. `link` is read for every
#: entry (its candidate cases on the panel), so every template has it.
NEEDS: dict[str, tuple[str, ...]] = {
    "case.reserve": ("case_prefix",),
    "drive.file_case": ("folders",),
    "case.extract": ("extraction.instructions", "extraction.fields"),
    "deadline.suggest": ("deadlines",),
    "deadline.activate": ("deadlines", "alerts"),
    "alert.urgent": ("alerts", "deadlines"),
    "draft.prepare": ("drafting", "deadlines"),
    "draft.write": ("drafting",),
    "draft.check": ("drafting",),
    "mail.send_approved": ("drafting",),
    "mail.confirm_sent": ("drafting",),
}
ALWAYS = ("link",)

DayUnit = Literal["business_days", "calendar_days", "hours"]
_CLOCK = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_PLACEHOLDER_SOURCE = re.compile(r"^(case|field|deadline)\.[a-z][a-z0-9_]*$")


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Link(_Section):
    reference_pattern: str

    @field_validator("reference_pattern")
    @classmethod
    def _compiles(cls, value: str) -> str:
        try:
            re.compile(value)
        except re.error as refused:
            raise ValueError(f"not a regular expression ({refused})") from None
        return value


class Folders(_Section):
    subfolders: list[str] = Field(min_length=1)
    originals: str

    @model_validator(mode="after")
    def _originals_is_a_subfolder(self) -> Folders:
        if self.originals not in self.subfolders:
            raise ValueError("originals is one of the subfolders")
        return self


class ExtractionField(_Section):
    name: str
    description: str
    required: bool = False


class Extraction(_Section):
    instructions: str | None = None
    fields: list[ExtractionField] | None = None


class DeadlineKind(_Section):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    name: str
    title: str
    from_: Literal["term"] | None = Field(None, alias="from")
    business_days_before: int | None = Field(None, ge=0)

    @model_validator(mode="after")
    def _one_basis(self) -> DeadlineKind:
        if (self.from_ is None) == (self.business_days_before is None):
            raise ValueError("a kind counts either from the term or business_days_before it")
        return self


class Deadlines(_Section):
    policy_version: str
    timezone: str
    cutoff: str
    default_day_unit: DayUnit
    units: dict[str, DayUnit | Literal["default"]]
    term_field: str
    urgent_within_hours: int = Field(gt=0)
    kinds: list[DeadlineKind] = Field(min_length=1)

    @field_validator("timezone")
    @classmethod
    def _known_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"{value} is not a time zone") from None
        return value

    @field_validator("cutoff")
    @classmethod
    def _clock(cls, value: str) -> str:
        if not _CLOCK.fullmatch(value):
            raise ValueError("an hour as HH:MM")
        return value

    @model_validator(mode="after")
    def _one_filing_kind(self) -> Deadlines:
        if sum(kind.from_ == "term" for kind in self.kinds) != 1:
            raise ValueError("exactly one kind counts from the term")
        return self


class AckWithin(_Section):
    milestone: int = Field(gt=0)
    urgent: int = Field(gt=0)


class AlertTexts(_Section):
    milestone: str
    urgent: str
    due: str
    open: str
    acknowledge: str
    acknowledged: str
    email_footer: str


class Alerts(_Section):
    milestones_hours_before: list[int] = Field(min_length=1)
    holder_role: str
    substitute_role: str
    ack_within_minutes: AckWithin
    date_format: str
    texts: AlertTexts


class Drafting(_Section):
    template_setting: str
    folder: str
    message_class: str
    writer_role: str
    name: str
    placeholders: dict[str, str]
    unsourced_marker: str
    date_format: str
    subject: str
    cover: str
    attachment_name: str

    @field_validator("placeholders")
    @classmethod
    def _sources(cls, value: dict[str, str]) -> dict[str, str]:
        wrong = [name for name, source in value.items() if not _PLACEHOLDER_SOURCE.fullmatch(source)]
        if wrong:
            raise ValueError(f"{', '.join(wrong)}: a source is case.<field>, field.<name> or deadline.<kind>")
        return value


class FollowUp(_Section):
    rule: str
    message_class: str
    title: str
    role: str
    due_days: int = Field(gt=0)


class ModelProfile(_Section):
    """A kind of model a template's steps ask for, in the template's words (roadmap MS5): what it is for, so whoever
    installs the template knows which of the tenant's models to give it."""

    description: str = Field(min_length=1, max_length=200)


class Settings(_Section):
    key: str
    version: str | int
    name: str
    #: `library`: flows other templates copy (roadmap MS6), never installed on its own.
    kind: Literal["project", "library"] = "project"
    case_prefix: str | None = Field(None, pattern=r"^[A-Z][A-Z0-9]{0,9}$")
    intake_flow: str | None = None
    folders: Folders | None = None
    link: Link | None = None
    intake_fields: list[str] | None = None
    register_fields: list[str] | None = None
    extraction: Extraction | None = None
    deadlines: Deadlines | None = None
    alerts: Alerts | None = None
    drafting: Drafting | None = None
    follow_ups: list[FollowUp] | None = None
    indicators: dict[str, Any] | None = None
    assistant_fields: list[str] | None = None
    model_profiles: dict[Key, ModelProfile] | None = None


def _detail(error: dict[str, Any]) -> str:
    where = ".".join(str(part) for part in error["loc"]) or "template.yaml"
    return f"{where}: {error['msg'].removeprefix('Value error, ')}"


def _has(settings: dict[str, Any], path: str) -> bool:
    value: Any = settings
    for part in path.split("."):
        if not isinstance(value, dict) or value.get(part) in (None, "", [], {}):
            return False
        value = value[part]
    return True


def _cross_problems(parsed: Settings) -> list[str]:
    """What one section says about another: the deadlines a placeholder or an indicator names."""
    kinds = {kind.name for kind in parsed.deadlines.kinds} if parsed.deadlines else set()
    found = []
    if parsed.drafting:
        found += [f"drafting.placeholders.{name}: {source} is not a deadline kind"
                  for name, source in parsed.drafting.placeholders.items()
                  if source.startswith("deadline.") and source.split(".", 1)[1] not in kinds]
    try:
        parse_bindings(parsed.indicators, kinds)
    except BindingInvalid as refused:
        found.append(f"indicators: {refused}")
    return found


def problems(settings: dict[str, Any], flows: list[FlowDefinition]) -> list[str]:
    """What keeps a version's settings from being read by its steps: a section of the wrong shape, or one a step
    needs that is missing (naming the step)."""
    try:
        parsed = Settings.model_validate(settings)
    except ValidationError as refused:
        return [_detail(error) for error in refused.errors()]
    found = _cross_problems(parsed)
    if parsed.kind == "project":
        found += [f"every template has {path}" for path in ALWAYS if not _has(settings, path)]
    for definition in flows:
        for node_id, node in definition.nodes.items():
            if not isinstance(node, ConnectorCall):
                continue
            found += [f"the step {definition.id}.{node_id} ({node.capability}) reads {path}, which is missing"
                      for path in NEEDS.get(node.capability, ()) if not _has(settings, path)]
            if node.model is not None and node.model not in (parsed.model_profiles or {}):
                found.append(f"the step {definition.id}.{node_id} names the model profile {node.model}, which "
                             "model_profiles does not declare")
    return found
