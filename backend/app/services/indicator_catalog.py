"""The platform's indicators (roadmap MR1): one definition per number, the same for every template.

Each indicator reads platform tables and verbs only, so it means the same in any template. A template binds, in an
`indicators` block of its `template.yaml`, only what the platform cannot know:

- `deadlines`: which of its deadline kinds have a met rate, and the platform verb on the case that meets them;
- `milestones`: durations between two platform verbs on the same entry, each with its key and title.

The block is checked when it is read (`bindings`): an unknown verb or deadline kind fails there, at publication and in
the test of every template, never in a report. Nothing else is configurable (D-MR11).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal

from ..models.events import VERBS
from .templates import TemplateRef, known, template_settings

Unit = Literal["count", "rate", "hours", "bands", "split", "per_case"]
LOCALES = ("pt-BR", "en-US")

#: Groupings every indicator offers, and the ones of work that sits at a function (department) and a desk.
TIME = frozenset({"day", "week"})
BASE = frozenset({"project", "carteira"}) | TIME
WORK = BASE | {"function", "desk"}
MEMBER = WORK | {"member"}
AGENT = frozenset({"project", "member"}) | TIME
GROUPINGS = ("project", "carteira", "function", "desk", "member", "day", "week")


@dataclass(frozen=True)
class Indicator:
    """One number: `unit` says how its facts add up; `now` that it is read at this moment, whatever the period;
    `members` that it is a number of each person or each agent of the team (D-MR2); `binding` that a template must
    bind it first."""

    key: str
    unit: Unit
    groupings: frozenset[str]
    texts: dict[str, tuple[str, str]]
    now: bool = False
    members: Literal["people", "agents"] | None = None
    binding: Literal["deadlines", "milestone"] | None = None

    def text(self, locale: str) -> tuple[str, str]:
        return self.texts.get(locale) or self.texts["pt-BR"]


def _t(pt_title: str, pt_definition: str, en_title: str, en_definition: str) -> dict[str, tuple[str, str]]:
    return {"pt-BR": (pt_title, pt_definition), "en-US": (en_title, en_definition)}


PLATFORM: tuple[Indicator, ...] = (
    Indicator("cases_opened", "count", BASE, _t(
        "Casos abertos", "Casos abertos no período.",
        "Cases opened", "Cases opened in the period.")),
    Indicator("cases_completed", "count", BASE, _t(
        "Casos concluídos", "Casos cujo fluxo terminou no período.",
        "Cases completed", "Cases whose flow finished in the period.")),
    Indicator("deadline_met_rate", "rate", BASE, _t(
        "Prazos cumpridos", "Dos prazos que venceram no período, a parte cumprida a tempo: o evento que o modelo associa "
        "ao prazo aconteceu até o vencimento da revisão em vigor.",
        "Deadlines met", "Of the deadlines due in the period, the share met in time: the event the template binds to "
        "the deadline happened by the due time of the revision in force."), binding="deadlines"),
    Indicator("deadlines_at_risk", "count", BASE - TIME, _t(
        "Prazos em risco", "Prazos em aberto que vencem nas próximas 4 horas.",
        "Deadlines at risk", "Open deadlines due within the next 4 hours."), now=True, binding="deadlines"),
    Indicator("deadlines_missed_open", "count", BASE - TIME, _t(
        "Prazos vencidos", "Prazos já vencidos sem o evento que os cumpre.",
        "Deadlines missed", "Deadlines past due without the event that meets them."), now=True, binding="deadlines"),
    Indicator("time_to_deadline_confirmed", "hours", BASE, _t(
        "Tempo até o prazo validado", "Horas entre a chegada da entrada e a confirmação do prazo por uma pessoa.",
        "Time to a confirmed deadline", "Hours between the entry's arrival and a person confirming the deadline."),
        binding="deadlines"),
    Indicator("wait_by_function", "split", frozenset({"project", "carteira", "function"}), _t(
        "Onde os casos esperam", "Horas médias de cada tarefa decidida no período: na fila (sem pessoa), com a pessoa e, "
        "por execução concluída, com a máquina (etapas automáticas).",
        "Where cases wait", "Average hours of each task decided in the period: in the queue (no person), with the "
        "person and, per finished run, with the machine (automated steps).")),
    Indicator("open_load_by_age", "bands", MEMBER - TIME, _t(
        "Carga em aberto por idade", "Tarefas em aberto agora, por tempo desde que foram abertas.",
        "Open load by age", "Tasks open now, by time since they were opened."), now=True, members="people"),
    Indicator("rework_rate", "rate", WORK, _t(
        "Retrabalho", "Das tarefas abertas no período, a parte que voltou a uma etapa já visitada.",
        "Rework", "Of the tasks opened in the period, the share back at a step already visited.")),
    Indicator("escalations", "count", BASE, _t(
        "Escalonamentos", "Avisos de prazo escalonados no período.",
        "Escalations", "Deadline alerts escalated in the period.")),
    Indicator("alerts_acknowledged_rate", "rate", BASE, _t(
        "Avisos atendidos", "Dos avisos entregues no período, a parte reconhecida antes de escalonar.",
        "Alerts acknowledged", "Of the alerts delivered in the period, the share acknowledged before escalating.")),
    Indicator("ai_calls_per_case", "per_case", BASE, _t(
        "Uso de IA por caso", "Chamadas ao modelo e tokens por caso, no período (sem custo).",
        "AI use per case", "Model calls and tokens per case in the period (no cost).")),
    Indicator("tasks_decided", "count", MEMBER, _t(
        "Tarefas decididas", "Tarefas decididas no período.",
        "Tasks decided", "Tasks decided in the period."), members="people"),
    Indicator("tasks_on_time_rate", "rate", MEMBER, _t(
        "Tarefas no prazo", "Das tarefas decididas no período, a parte decidida até o vencimento da tarefa.",
        "Tasks on time", "Of the tasks decided in the period, the share decided by the task's due time."), members="people"),
    Indicator("time_to_decide", "hours", MEMBER, _t(
        "Tempo para decidir", "Horas entre a tarefa chegar à pessoa e a decisão.",
        "Time to decide", "Hours between the task reaching the person and the decision."), members="people"),
    Indicator("tasks_reassigned_away", "count", MEMBER, _t(
        "Tarefas repassadas", "Tarefas tiradas de quem as tinha e dadas a outra pessoa ou à fila, no período.",
        "Tasks reassigned away", "Tasks taken from whoever had them and given to someone else or the queue."),
        members="people"),
    Indicator("agent_steps", "count", AGENT, _t(
        "Etapas dos agentes", "Etapas feitas pelos agentes no período.",
        "Agent steps", "Steps the agents did in the period."), members="agents"),
    Indicator("agent_failures", "count", AGENT, _t(
        "Falhas dos agentes", "Etapas dos agentes que falharam no período.",
        "Agent failures", "Agent steps that failed in the period."), members="agents"),
)
_PLATFORM_KEYS = {i.key for i in PLATFORM}


class BindingInvalid(ValueError):
    """A template's `indicators` block that does not match the platform's verbs or the template's deadline kinds."""


@dataclass(frozen=True)
class Bindings:
    """What a template bound: deadline kind -> meeting verb, and its milestones as indicators."""

    deadlines: dict[str, str]
    milestones: dict[str, tuple[str, str]]
    indicators: tuple[Indicator, ...]


_KEY = re.compile(r"^[a-z][a-z0-9_]{0,62}$")


def _milestone(entry: Any) -> Indicator:
    if not isinstance(entry, dict) or not _KEY.match(str(entry.get("key", ""))):
        raise BindingInvalid(f"a milestone needs a key of lowercase letters, digits and _: {entry!r}")
    for side in ("from", "to"):
        if entry.get(side) not in VERBS:
            raise BindingInvalid(f"milestone {entry['key']!r}: {side} {entry.get(side)!r} is not a platform verb")
    if entry["key"] in _PLATFORM_KEYS:
        raise BindingInvalid(f"milestone {entry['key']!r} takes the key of a platform indicator")
    title = entry.get("title") or {}
    if not isinstance(title, dict) or not all(isinstance(title.get(locale), str) and title[locale] for locale in LOCALES):
        raise BindingInvalid(f"milestone {entry['key']!r} needs a title in {', '.join(LOCALES)}")
    texts = {locale: (title[locale], _MILESTONE_DEFINITION[locale].format(start=entry["from"], end=entry["to"]))
             for locale in LOCALES}
    return Indicator(entry["key"], "hours", BASE, texts, binding="milestone")


_MILESTONE_DEFINITION = {
    "pt-BR": "Horas entre o primeiro evento \"{start}\" de uma entrada e o primeiro \"{end}\" depois dele.",
    "en-US": "Hours between an entry's first \"{start}\" event and the first \"{end}\" after it.",
}


def parse_bindings(block: Any, deadline_kinds: set[str]) -> Bindings:
    """The bindings of one `indicators` block; `BindingInvalid` names the first thing that does not match."""
    block = block or {}
    if not isinstance(block, dict) or set(block) - {"deadlines", "milestones"}:
        raise BindingInvalid("the indicators block has only `deadlines` and `milestones`")
    deadlines: dict[str, str] = {}
    for kind, entry in (block.get("deadlines") or {}).items():
        if kind not in deadline_kinds:
            raise BindingInvalid(f"deadline kind {kind!r} is not one of the template's")
        verb = (entry or {}).get("met_by")
        if verb not in VERBS:
            raise BindingInvalid(f"deadline kind {kind!r}: met_by {verb!r} is not a platform verb")
        deadlines[kind] = verb
    milestones = tuple(_milestone(entry) for entry in block.get("milestones") or [])
    if len({m.key for m in milestones}) != len(milestones):
        raise BindingInvalid("two milestones share a key")
    ends = {m.key: (e["from"], e["to"]) for m, e in zip(milestones, block.get("milestones") or [])}
    return Bindings(deadlines, ends, milestones)


@cache
def bindings(template_key: TemplateRef) -> Bindings:
    """The template's bindings; none for a project without a template or a template without the block."""
    if not known(template_key):
        return Bindings({}, {}, ())
    settings = template_settings(template_key)
    kinds = {kind["name"] for kind in (settings.get("deadlines") or {}).get("kinds", [])}
    return parse_bindings(settings.get("indicators"), kinds)


def catalogue(template_keys: set[str | None]) -> list[Indicator]:
    """The indicators of these templates: the platform's, then each template's milestones, once."""
    milestones: dict[str, Indicator] = {}
    for key in sorted(k for k in template_keys if k):
        for indicator in bindings(key).indicators:
            milestones.setdefault(indicator.key, indicator)
    return [*PLATFORM, *milestones.values()]


def find(key: str, template_keys: set[str | None]) -> Indicator | None:
    return next((i for i in catalogue(template_keys) if i.key == key), None)


def describe(indicator: Indicator, locale: str, bound: bool) -> dict[str, Any]:
    """What a reader needs to use an indicator: its words, unit, groupings, and whether it is set up."""
    title, definition = indicator.text(locale)
    return {"key": indicator.key, "title": title, "definition": definition, "unit": indicator.unit,
            "groupings": [g for g in GROUPINGS if g in indicator.groupings], "now": indicator.now,
            "members": indicator.members, "bound": bound}
