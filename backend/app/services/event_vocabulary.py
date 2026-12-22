"""A template's words for the office's events (roadmap EV0 step 3): `templates/<directory>/vocabulary.yaml`.

The platform owns the verbs (`office_events.py`); the template says what a step acts on (a term), how its verb reads
in the office's words (a phrase), and what a task's decision means. Events store keys; this module turns them into
words when an event is read, in the reader's language, falling back to the platform's sentence when the template is
silent. A node may also name the place it acts on in a system (`where`, roadmap RA0). Publishing a flow checks the
vocabulary against it (`problems`), so the two cannot drift apart unnoticed.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import cache
from typing import Any

import yaml

from ..flows.catalog import Capability
from ..flows.definition import ConnectorCall, FlowDefinition, HumanTask
from .templates import TEMPLATES

LOCALES = ("pt-BR", "en-US")
DEFAULT_LOCALE = "pt-BR"
_EMPTY: dict[str, Any] = {"terms": {}, "sources": {}, "flows": {}}


@cache
def vocabulary(template_key: str | None) -> dict[str, Any]:
    """The template's vocabulary; empty for a project without a template or a template without the file."""
    if template_key not in TEMPLATES:
        return _EMPTY
    path = TEMPLATES[template_key].path / "vocabulary.yaml"
    if not path.exists():
        return _EMPTY
    return _EMPTY | (yaml.safe_load(path.read_text(encoding="utf-8")) or {})


def declares_term(template_key: str | None, term: str) -> bool:
    return term in vocabulary(template_key)["terms"]


def _flow(template_key: str | None, flow_key: str | None) -> dict[str, Any]:
    return vocabulary(template_key)["flows"].get(flow_key or "", {}) or {}


def node_term(template_key: str | None, flow_key: str | None, node: str) -> str | None:
    """The term of what `node` acts on, when the template names one."""
    return (_flow(template_key, flow_key).get("nodes", {}).get(node) or {}).get("term")


def _places(entry: dict[str, Any] | None) -> dict[str, str] | str | None:
    return (entry or {}).get("where")


def node_place(template_key: str | None, flow_key: str | None, node: str, system: str) -> str | None:
    """The term of the place the node acts on in `system` ("a pasta do caso"), when the template names one
    (roadmap RA0 step 4). `where` is one term, or one term per system for a node that touches several."""
    where = _places(_flow(template_key, flow_key).get("nodes", {}).get(node))
    return where.get(system) if isinstance(where, dict) else where


def source_term(template_key: str | None, source: str) -> str | None:
    """The term of an entry that came from `source` (`gmail`, `sheet`)."""
    return vocabulary(template_key)["sources"].get(source)


def _in_locale(words: dict[str, str] | None, locale: str) -> str | None:
    if not words:
        return None
    return words.get(locale) or words.get(DEFAULT_LOCALE)


def term_label(template_key: str | None, term: str | None, locale: str) -> str | None:
    return _in_locale(vocabulary(template_key)["terms"].get(term or ""), locale)


def node_phrase(template_key: str | None, flow_key: str | None, node: str | None, locale: str) -> str | None:
    """How the node's verb reads in the office's words; None when the platform's sentence applies."""
    return _in_locale((_flow(template_key, flow_key).get("nodes", {}).get(node or "") or {}).get("phrase"), locale)


def decision_phrase(template_key: str | None, flow_key: str | None, node: str | None, decision: str | None,
                    locale: str) -> str | None:
    return _in_locale(_flow(template_key, flow_key).get("decisions", {}).get(f"{node}.{decision}"), locale)


def _place_problems(template_key: str | None, node: str, where: dict[str, str] | str, spec: Any,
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


def problems(template_key: str | None, definition: FlowDefinition,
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
