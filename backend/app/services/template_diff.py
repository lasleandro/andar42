"""The difference between two versions of a template (roadmap WB4 step 2): structural, flow by flow.

For each flow: nodes added and removed; nodes changed, apart from where they go; routes added, removed or sent
elsewhere (a route is a node, a label and a target); and the flow's words that changed in `vocabulary.yaml`. Then
which of the other files changed. Compared after parsing, never as text, so a comment or a key's order is no
difference.
"""

from __future__ import annotations

from typing import Any

import yaml

from ..flows.definition import DefinitionError, parse_definition
from ..flows.validator import edges

#: The fields that say where a node goes: compared as routes, not as the node's own change.
_ROUTING = ("routes", "next", "otherwise", "on_limit")


def _flows(files: dict[str, str]) -> dict[str, Any]:
    found = {}
    for name, text in files.items():
        if name.startswith("flows/"):
            try:
                definition = parse_definition(text)
            except DefinitionError:
                continue
            found[definition.id] = definition
    return found


def _settled(node: Any) -> dict[str, Any]:
    """A node's fields without where it goes."""
    body = node.model_dump(mode="json", exclude_defaults=True)
    for name in _ROUTING:
        body.pop(name, None)
    if "when" in body:
        body["when"] = [{k: v for k, v in condition.items() if k != "then"} for condition in body["when"]]
    return body


def _routes(definition: Any) -> dict[tuple[str, str], str]:
    return {(name, label): target for name, node in definition.nodes.items() for label, target in edges(node)}


def _words(files: dict[str, str], flow: str) -> dict[str, Any]:
    vocabulary = yaml.safe_load(files.get("vocabulary.yaml") or "") or {}
    return (vocabulary.get("flows") or {}).get(flow) or {}


def _flat(words: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in words.items():
        if isinstance(value, dict):
            flat |= _flat(value, f"{prefix}{key}.")
        else:
            flat[f"{prefix}{key}"] = value
    return flat


def _flow_diff(before: Any, after: Any, old_files: dict[str, str], new_files: dict[str, str], flow: str) -> dict[str, Any]:
    old_nodes, new_nodes = (before.nodes if before else {}), (after.nodes if after else {})
    old_routes, new_routes = (_routes(before) if before else {}), (_routes(after) if after else {})
    routes = [{"node": node, "label": label, "from": old_routes.get((node, label)), "to": new_routes.get((node, label))}
              for node, label in sorted(set(old_routes) | set(new_routes))
              if old_routes.get((node, label)) != new_routes.get((node, label))]
    old_words, new_words = _flat(_words(old_files, flow)), _flat(_words(new_files, flow))
    return {
        "flow": flow,
        "status": "added" if before is None else "removed" if after is None else "changed",
        "nodes_added": sorted(set(new_nodes) - set(old_nodes)),
        "nodes_removed": sorted(set(old_nodes) - set(new_nodes)),
        "nodes_changed": sorted(n for n in set(old_nodes) & set(new_nodes)
                                if _settled(old_nodes[n]) != _settled(new_nodes[n])),
        "routes": routes,
        "words": [{"key": key, "from": old_words.get(key), "to": new_words.get(key)}
                  for key in sorted(set(old_words) | set(new_words)) if old_words.get(key) != new_words.get(key)],
    }


def _empty(diff: dict[str, Any]) -> bool:
    return not any(diff[k] for k in ("nodes_added", "nodes_removed", "nodes_changed", "routes", "words"))


def compare(old_files: dict[str, str], new_files: dict[str, str]) -> dict[str, Any]:
    """What changed from one version's files to another's."""
    old_flows, new_flows = _flows(old_files), _flows(new_files)
    flows = [_flow_diff(old_flows.get(f), new_flows.get(f), old_files, new_files, f)
             for f in sorted(set(old_flows) | set(new_flows))]
    others = sorted(name for name in set(old_files) | set(new_files)
                    if not name.startswith("flows/") and name != "template.yaml"
                    and yaml.safe_load(old_files.get(name) or "") != yaml.safe_load(new_files.get(name) or ""))
    return {"flows": [d for d in flows if d["status"] != "changed" or not _empty(d)], "files_changed": others}
