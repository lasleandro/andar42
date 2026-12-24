"""A template's words for the office's events (roadmap EV0 step 3): `templates/<directory>/vocabulary.yaml`.

The platform owns the verbs (`office_events.py`); the template says what a step acts on (a term), how its verb reads
in the office's words (a phrase), and what a task's decision means. Events store keys; this module turns them into
words when an event is read, in the reader's language, falling back to the platform's sentence when the template is
silent. A node may also name the place it acts on in a system (`where`, roadmap RA0). Publishing a flow checks the
vocabulary against it (`problems`), so the two cannot drift apart unnoticed.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..flows.catalog import Capability
from ..flows.definition import ConnectorCall, FlowDefinition, HumanTask
from .templates import TemplateRef, by_reference, template_ontology, template_plan, template_vocabulary

LOCALES = ("pt-BR", "en-US")
DEFAULT_LOCALE = "pt-BR"
_EMPTY: dict[str, Any] = {"terms": {}, "sources": {}, "flows": {}, "objects": {}}


@by_reference
def vocabulary(template_key: TemplateRef) -> dict[str, Any]:
    """The template's vocabulary; empty for a project without a template or a template without the file."""
    return _EMPTY | (template_vocabulary(template_key) or {})


def declares_term(template_key: TemplateRef, term: str) -> bool:
    return term in vocabulary(template_key)["terms"]


def _flow(template_key: TemplateRef, flow_key: str | None) -> dict[str, Any]:
    return vocabulary(template_key)["flows"].get(flow_key or "", {}) or {}


def node_term(template_key: TemplateRef, flow_key: str | None, node: str) -> str | None:
    """The term of what `node` acts on, when the template names one."""
    return (_flow(template_key, flow_key).get("nodes", {}).get(node) or {}).get("term")


def _places(entry: dict[str, Any] | None) -> dict[str, str] | str | None:
    return (entry or {}).get("where")


def node_place(template_key: TemplateRef, flow_key: str | None, node: str, system: str) -> str | None:
    """The term of the place the node acts on in `system` ("a pasta do caso"), when the template names one
    (roadmap RA0 step 4). `where` is one term, or one term per system for a node that touches several."""
    where = _places(_flow(template_key, flow_key).get("nodes", {}).get(node))
    return where.get(system) if isinstance(where, dict) else where


def source_term(template_key: TemplateRef, source: str) -> str | None:
    """The term of an entry that came from `source` (`gmail`, `sheet`)."""
    return vocabulary(template_key)["sources"].get(source)


def _in_locale(words: dict[str, str] | None, locale: str) -> str | None:
    if not words:
        return None
    return words.get(locale) or words.get(DEFAULT_LOCALE)


def term_label(template_key: TemplateRef, term: str | None, locale: str) -> str | None:
    return _in_locale(vocabulary(template_key)["terms"].get(term or ""), locale)


def node_phrase(template_key: TemplateRef, flow_key: str | None, node: str | None, locale: str) -> str | None:
    """How the node's verb reads in the office's words; None when the platform's sentence applies."""
    return _in_locale((_flow(template_key, flow_key).get("nodes", {}).get(node or "") or {}).get("phrase"), locale)


def decision_phrase(template_key: TemplateRef, flow_key: str | None, node: str | None, decision: str | None,
                    locale: str) -> str | None:
    return _in_locale(_flow(template_key, flow_key).get("decisions", {}).get(f"{node}.{decision}"), locale)


def _place_problems(template_key: TemplateRef, node: str, where: dict[str, str] | str, spec: Any,
                    capabilities: Mapping[str, Capability]) -> list[str]:
    """A `where` must name declared terms, and only systems the node's capability touches."""
    capability = capabilities.get(spec.capability) if isinstance(spec, ConnectorCall) else None
    if capability is None:
        return [f"node {node!r} names a place, but it calls no capability of the catalog"]
    touched = {touch.system for touch in capability.touches}
    by_system = where if isinstance(where, dict) else {system: where for system in touched}
    found = [f"node {node!r} names a place in {system!r}, which its capability does not touch"
             for system in by_system if system not in touched]
    found += [f"node {node!r} uses term {term!r}, which the vocabulary does not declare"
              for term in by_system.values() if not declares_term(template_key, term)]
    return found


def problems(template_key: TemplateRef, definition: FlowDefinition,
             capabilities: Mapping[str, Capability] | None = None) -> list[str]:
    """What in the template's vocabulary for this flow does not match it: a node it does not have, a decision its
    task does not offer, a term the vocabulary does not declare, a place in a system the node does not touch. Empty
    when they agree (or the flow has no words)."""
    words = _flow(template_key, definition.id)
    found: list[str] = []
    for node, entry in (words.get("nodes") or {}).items():
        if node not in definition.nodes:
            found.append(f"the vocabulary names node {node!r}, which the flow does not have")
            continue
        if (entry or {}).get("term") and not declares_term(template_key, entry["term"]):
            found.append(f"node {node!r} uses term {entry['term']!r}, which the vocabulary does not declare")
        if _places(entry) and capabilities is not None:
            found += _place_problems(template_key, node, _places(entry), definition.nodes[node], capabilities)
    for key in words.get("decisions") or {}:
        node, _, decision = key.partition(".")
        spec = definition.nodes.get(node)
        if not isinstance(spec, HumanTask) or decision not in spec.decisions:
            found.append(f"the vocabulary names decision {key!r}, which the flow does not offer")
    return found


# ── The words of the declared types (roadmap ON0 step 4) ───────────────────


def _objects(template_key: TemplateRef) -> dict[str, Any]:
    return vocabulary(template_key).get("objects") or {}


def type_term(template_key: TemplateRef, type_key: str) -> str | None:
    """The term of a declared type ("a nota fiscal"), when the template names one."""
    return ((_objects(template_key).get("types") or {}).get(type_key) or {}).get("term")


def attribute_label(template_key: TemplateRef, type_key: str, attribute: str, locale: str) -> str | None:
    entry = (_objects(template_key).get("types") or {}).get(type_key) or {}
    return _in_locale((entry.get("attributes") or {}).get(attribute), locale)


def state_label(template_key: TemplateRef, type_key: str, state: str, locale: str) -> str | None:
    entry = (_objects(template_key).get("types") or {}).get(type_key) or {}
    return _in_locale((entry.get("states") or {}).get(state), locale)


def link_label(template_key: TemplateRef, link_key: str, locale: str) -> str | None:
    return _in_locale((_objects(template_key).get("links") or {}).get(link_key), locale)


def milestone_label(template_key: TemplateRef, key: str, locale: str) -> str | None:
    """How the office names a milestone of its case plan (roadmap ON5)."""
    return _in_locale((vocabulary(template_key).get("milestones") or {}).get(key), locale)


def _labels_problems(where: str, declared: list[str], words: dict[str, Any]) -> list[str]:
    found = [f"{where} {name!r} has no words" for name in declared
             if not isinstance(words.get(name), dict) or any(not words[name].get(locale) for locale in LOCALES)]
    found += [f"the vocabulary names {where} {name!r}, which the ontology does not declare"
              for name in words if name not in declared]
    return found


def ontology_problems(template_key: TemplateRef) -> list[str]:
    """What in the words of the template's declared types does not match its ontology: a type without a declared
    term, an attribute, state, link or plan milestone without words in every locale, or words for something not
    declared."""
    ontology = template_ontology(template_key)
    words = _objects(template_key)
    types_words = words.get("types") or {}
    found: list[str] = []
    for key, spec in ontology.types.items():
        entry = types_words.get(key) or {}
        if not entry.get("term"):
            found.append(f"type {key!r} has no term")
        elif not declares_term(template_key, entry["term"]):
            found.append(f"type {key!r} uses term {entry['term']!r}, which the vocabulary does not declare")
        found += _labels_problems(f"attribute of {key}", list(spec.attributes), entry.get("attributes") or {})
        found += _labels_problems(f"state of {key}", list(spec.states), entry.get("states") or {})
    found += [f"the vocabulary names type {key!r}, which the ontology does not declare"
              for key in types_words if key not in ontology.types]
    found += _labels_problems("link", list(ontology.links), words.get("links") or {})
    found += _labels_problems("milestone", list(template_plan(template_key).milestones),
                              vocabulary(template_key).get("milestones") or {})
    return found


# ── The words the screens show by key (roadmap WB5) ────────────────────────


#: The kernel types a screen is named after, whose noun a template may give in `kernel` (roadmap WB5 step 2).
SCREEN_NOUNS = frozenset({"draft"})


def screen_word_problems(template_key: TemplateRef, definitions: list[FlowDefinition],
                         capabilities: Mapping[str, Capability]) -> list[str]:
    """What in the template's `functions`, `decisions` and `capabilities` words does not match its flows: a function
    no task is given to, a decision no task offers, a capability the catalog does not have, or words missing a
    locale; and a `kernel` noun for a type no screen is named after, or naming a missing term."""
    tasks = [node for definition in definitions for node in definition.nodes.values() if isinstance(node, HumanTask)]
    named = {"function": {task.role for task in tasks},
             "decision": {decision for task in tasks for decision in task.decisions},
             "capability": set(capabilities)}
    found: list[str] = []
    for kind, known_keys in named.items():
        for key, words in (vocabulary(template_key).get(f"{kind[:-1]}ies" if kind == "capability" else f"{kind}s")
                           or {}).items():
            if key not in known_keys:
                found.append(f"the vocabulary names {kind} {key!r}, which the flows do not have")
            elif not isinstance(words, dict) or any(not words.get(locale) for locale in LOCALES):
                found.append(f"{kind} {key!r} has no words in every locale")
    terms = vocabulary(template_key).get("terms") or {}
    for kernel_type, term in (vocabulary(template_key).get("kernel") or {}).items():
        if kernel_type not in SCREEN_NOUNS:
            found.append(f"the vocabulary names kernel type {kernel_type!r}, which no screen is named after")
        elif term not in terms:
            found.append(f"kernel type {kernel_type!r} names term {term!r}, which the vocabulary does not have")
    return found
