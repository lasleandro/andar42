"""One resolver for a project's words (roadmap WB5 step 3, WB6 step 3): the tenant's label, then the template's
vocabulary, then the platform's default, in the reader's locale.

Every surface that shows a template word (the panel, the office, events, reports, the MCP tools) reads it here, so a
tenant's renaming reaches all of them; `tests/test_labels.py` fails when a surface reads the vocabulary directly. A
locale without an override falls back to the template's word in that locale, never to another locale's override.
Desk names have no locale in the template, so their override (`ANY_LOCALE`) applies in every locale.
"""

from __future__ import annotations

import unicodedata
from typing import Any

from ..models import Project
from .event_vocabulary import (DEFAULT_LOCALE, LOCALES, attribute_label, decision_phrase, link_label, node_phrase,
                               node_place, type_term, vocabulary)
from .templates import get, template_office, template_ontology, template_plan, template_ref

#: The project's settings key of the tenant's labels: `{label_key: {locale: text}}`.
LABELS = "labels"
#: The locale of an override that applies in every locale (a desk's name).
ANY_LOCALE = "*"

#: What each capability of the product does, in the platform's words. A template may say it in its own
#: (`capabilities` in `vocabulary.yaml`); `tests/test_labels.py` keeps this in step with the product catalog.
CAPABILITY_WORDS: dict[str, dict[str, str]] = {
    "entry.propose_link": {"pt-BR": "propor vínculo", "en-US": "propose a link"},
    "entry.attach": {"pt-BR": "vincular ao caso", "en-US": "link to the case"},
    "entry.block": {"pt-BR": "bloquear entrada", "en-US": "block the entry"},
    "entry.discard": {"pt-BR": "descartar entrada", "en-US": "discard the entry"},
    "case.reserve": {"pt-BR": "reservar código", "en-US": "reserve a code"},
    "case.open": {"pt-BR": "abrir caso", "en-US": "open the case"},
    "case.extract": {"pt-BR": "ler o documento", "en-US": "read the document"},
    "drive.file_case": {"pt-BR": "arquivar no Drive", "en-US": "file in Drive"},
    "sheet.register_case": {"pt-BR": "registrar na planilha", "en-US": "register in the spreadsheet"},
    "sheet.write_object": {"pt-BR": "gravar a linha de um registro na planilha",
                           "en-US": "write a record's row in the spreadsheet"},
    "object.create": {"pt-BR": "criar um registro", "en-US": "create a record"},
    "object.find": {"pt-BR": "procurar um registro", "en-US": "find a record"},
    "object.read": {"pt-BR": "conferir um registro", "en-US": "check a record"},
    "object.revise": {"pt-BR": "atualizar um registro", "en-US": "update a record"},
    "object.transition": {"pt-BR": "mudar a situação de um registro", "en-US": "move a record to a state"},
    "object.link": {"pt-BR": "vincular registros", "en-US": "link records"},
    "object.extract": {"pt-BR": "ler os documentos", "en-US": "read the documents"},
    "entry.extract": {"pt-BR": "ler a mensagem e os anexos", "en-US": "read the message and its attachments"},
    "entry.classify": {"pt-BR": "classificar a mensagem", "en-US": "classify the message"},
    "deadline.suggest": {"pt-BR": "sugerir prazos", "en-US": "suggest deadlines"},
    "deadline.activate": {"pt-BR": "ativar prazos", "en-US": "activate deadlines"},
    "alert.urgent": {"pt-BR": "avisar a urgência", "en-US": "raise the urgency"},
    "draft.prepare": {"pt-BR": "preparar o rascunho", "en-US": "prepare the draft"},
    "draft.write": {"pt-BR": "escrever o rascunho no Docs", "en-US": "write the draft in Docs"},
    "draft.check": {"pt-BR": "conferir o rascunho", "en-US": "check the draft"},
    "mail.send_approved": {"pt-BR": "enviar a resposta aprovada", "en-US": "send the approved answer"},
    "mail.confirm_sent": {"pt-BR": "procurar o envio na caixa", "en-US": "look for the send in the mailbox"},
    "mail.record_manual": {"pt-BR": "registrar envio manual", "en-US": "record a send by hand"},
    "followup.create": {"pt-BR": "criar a providência", "en-US": "create the follow-up"},
}


def _in_locale(words: dict[str, str] | None, locale: str) -> str | None:
    if not words:
        return None
    return words.get(locale) or words.get(DEFAULT_LOCALE)


def overrides(project: Project | None) -> dict[str, dict[str, str]]:
    """The tenant's labels of the project: `{label_key: {locale: text}}`."""
    return dict(((project.settings or {}) if project is not None else {}).get(LABELS) or {})


def override(project: Project | None, key: str, locale: str) -> str | None:
    """The tenant's word for `key` in `locale`, or its word for every locale; None when it kept the template's."""
    entry = overrides(project).get(key) or {}
    return entry.get(locale) or entry.get(ANY_LOCALE)


def desk_title(project: Project, desk_key: str, template_title: str) -> str:
    """A desk's name: the tenant's, else the template's."""
    return override(project, f"desk.{desk_key}", ANY_LOCALE) or template_title


class Words:
    """A project's words in one locale."""

    def __init__(self, project: Project | None, locale: str = DEFAULT_LOCALE):
        self.project = project
        self.ref = template_ref(project)
        self.locale = locale if locale in LOCALES else DEFAULT_LOCALE
        self.vocabulary = vocabulary(self.ref)

    def _own(self, key: str, template_words: dict[str, str] | None) -> str | None:
        return override(self.project, key, self.locale) or _in_locale(template_words, self.locale)

    def _section(self, name: str) -> dict[str, Any]:
        return self.vocabulary.get(name) or {}

    def term(self, key: str | None) -> str | None:
        return self._own(f"term.{key}", self._section("terms").get(key)) if key else None

    def function(self, key: str | None) -> str | None:
        return self._own(f"function.{key}", self._section("functions").get(key)) if key else None

    def decision(self, key: str | None) -> str | None:
        """A decision's label, on its button."""
        return self._own(f"decision.{key}", self._section("decisions").get(key)) if key else None

    def capability(self, key: str | None) -> str | None:
        if not key:
            return None
        return _in_locale(self._section("capabilities").get(key) or CAPABILITY_WORDS.get(key), self.locale)

    def phrase(self, flow: str | None, node: str | None) -> str | None:
        """How a node's verb reads in the office's words; None when the platform's sentence applies."""
        return node_phrase(self.ref, flow, node, self.locale)

    def decision_phrase(self, flow: str | None, node: str | None, outcome: str | None) -> str | None:
        return decision_phrase(self.ref, flow, node, outcome, self.locale)

    def place(self, flow: str | None, node: str, system: str) -> str | None:
        return self.term(node_place(self.ref, flow, node, system))

    def type_label(self, type_key: str) -> str | None:
        return self.term(type_term(self.ref, type_key))

    def attribute(self, type_key: str, attribute: str) -> str | None:
        return attribute_label(self.ref, type_key, attribute, self.locale)

    def state(self, type_key: str, state: str | None) -> str | None:
        if not state:
            return None
        entry = (self._section("objects").get("types") or {}).get(type_key) or {}
        return self._own(f"state.{type_key}.{state}", (entry.get("states") or {}).get(state))

    def link(self, link_key: str) -> str | None:
        return link_label(self.ref, link_key, self.locale)

    def milestone(self, key: str) -> str | None:
        return self._own(f"milestone.{key}", self._section("milestones").get(key))

    def noun(self, kernel_type: str) -> str | None:
        """The template's noun for a kernel type a screen is named after (`kernel: {draft: <term>}`), without its
        article: None when the template names none and the platform's word applies."""
        term = self.term((self._section("kernel") or {}).get(kernel_type))
        if not term:
            return None
        first, _, rest = term.partition(" ")
        return rest if rest and first.lower() in ARTICLES.get(self.locale, frozenset()) else term

    def bundle(self) -> dict[str, dict[str, str]]:
        """The words the screens look up by key: functions, decisions, capabilities and the nouns of the kernel
        types the screens are named after."""
        def named(kind: str, keys: set[str]) -> dict[str, str]:
            found = {key: getattr(self, kind)(key) for key in sorted(keys)}
            return {key: word for key, word in found.items() if word}

        own = overrides(self.project)
        keys = {kind: set(self._section(f"{kind}s")) | {k.split(".", 1)[1] for k in own if k.startswith(f"{kind}.")}
                for kind in ("function", "decision")}
        return {"functions": named("function", keys["function"]), "decisions": named("decision", keys["decision"]),
                "capabilities": named("capability", set(CAPABILITY_WORDS) | set(self._section("capabilities"))),
                "nouns": named("noun", set(self._section("kernel")))}


# ── What a tenant may rename (roadmap WB6) ─────────────────────────────────

#: The longest label a tenant may give.
MAX_LABEL = 60
#: The articles a label in the article form starts with, per locale.
ARTICLES: dict[str, frozenset[str]] = {
    "pt-BR": frozenset({"o", "a", "os", "as", "um", "uma", "uns", "umas"}),
    "en-US": frozenset({"the", "a", "an"}),
}
#: The project's own name: kept in `Project.name`, not in the labels.
PROJECT_NAME = "project.name"


class LabelRefused(ValueError):
    """A label the tenant may not set: `reason` is `unknown`, `length`, `control` or `article`."""

    def __init__(self, key: str, reason: str):
        super().__init__(f"{key}: {reason}")
        self.key, self.reason = key, reason


def _form(word: str, locale: str) -> str:
    """`article` when the template's word starts with an article of the locale ("o caso"), else `plain`."""
    first = word.split(" ", 1)[0].lower()
    return "article" if first in ARTICLES.get(locale, frozenset()) else "plain"


def _entry(key: str, kind: str, default: str, value: str | None, locale: str, localized: bool = True) -> dict[str, Any]:
    return {"key": key, "kind": kind, "default": default, "value": value if value != default else None,
            "form": _form(default, locale) if localized else "plain", "localized": localized}


def catalog(project: Project, locale: str) -> list[dict[str, Any]]:
    """Every word of the project the tenant may rename, with the template's word and the tenant's (None when kept).
    Never keys, never structure, never the platform's words (D-WB6)."""
    words = Words(project, locale)
    own = overrides(project)
    template = get(words.ref)

    def mine(key: str, localized: bool = True) -> str | None:
        entry = own.get(key) or {}
        return entry.get(words.locale if localized else ANY_LOCALE)

    def section(kind: str, name: str) -> list[dict[str, Any]]:
        return [_entry(f"{kind}.{key}", kind, _in_locale(texts, words.locale) or key, mine(f"{kind}.{key}"), words.locale)
                for key, texts in (words._section(name) or {}).items()]

    found = [_entry(PROJECT_NAME, "project", template.name if template else project.name, project.name, words.locale,
                    localized=False)]
    found += section("term", "terms") + section("function", "functions")
    found += [_entry(f"desk.{desk['key']}", "desk", desk["title"], mine(f"desk.{desk['key']}", False), words.locale,
                     localized=False) for desk in (template_office(words.ref)["desks"] if template else [])]
    found += section("decision", "decisions")
    types_words = (words._section("objects").get("types") or {})
    for type_key, spec in (template_ontology(words.ref).types.items() if template else ()):
        states = (types_words.get(type_key) or {}).get("states") or {}
        found += [_entry(f"state.{type_key}.{state}", "state", _in_locale(states.get(state), words.locale) or state,
                         mine(f"state.{type_key}.{state}"), words.locale) for state in spec.states]
    milestones = words._section("milestones")
    found += [_entry(f"milestone.{key}", "milestone", _in_locale(milestones.get(key), words.locale) or key,
                     mine(f"milestone.{key}"), words.locale)
              for key in (template_plan(words.ref).milestones if template else ())]
    return found


def _checked(entry: dict[str, Any], text: str, locale: str) -> str:
    text = text.strip()
    if not 1 <= len(text) <= MAX_LABEL:
        raise LabelRefused(entry["key"], "length")
    if any(unicodedata.category(char).startswith("C") for char in text):
        raise LabelRefused(entry["key"], "control")
    if entry["form"] == "article" and _form(text, locale) != "article":
        raise LabelRefused(entry["key"], "article")
    return text


def _put(own: dict[str, dict[str, str]], key: str, slot: str, text: str | None) -> None:
    words = own.setdefault(key, {})
    if text is None:
        words.pop(slot, None)
    else:
        words[slot] = text
    if not words:
        del own[key]


def set_labels(project: Project, locale: str, changes: dict[str, str | None]) -> list[dict[str, Any]]:
    """Apply the tenant's words for `locale`: a text renames, None (or the template's word) goes back to the
    template's. Returns each change with its old and new word, for the trail. Nothing is applied when one is refused."""
    locale = locale if locale in LOCALES else DEFAULT_LOCALE
    by_key = {entry["key"]: entry for entry in catalog(project, locale)}
    own = {key: dict(value) for key, value in overrides(project).items()}
    applied: list[dict[str, Any]] = []
    name = project.name
    for key, text in changes.items():
        entry = by_key.get(key)
        if entry is None:
            raise LabelRefused(key, "unknown")
        new = None if text is None else _checked(entry, text, locale)
        new = None if new == entry["default"] else new
        old = entry["value"] or entry["default"]
        if key == PROJECT_NAME:
            name = new or entry["default"]
        else:
            _put(own, key, locale if entry["localized"] else ANY_LOCALE, new)
        if (new or entry["default"]) != old:
            applied.append({"key": key, "from": old, "to": new or entry["default"]})
    project.name = name
    project.settings = {**(project.settings or {}), LABELS: own}
    return applied
