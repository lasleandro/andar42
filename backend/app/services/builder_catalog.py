"""The editor's palette for one template draft (roadmap WB1 step 3): what its flows can be built from.

The node types with the JSON Schema of each and how it leaves; each capability the platform registers, grouped by
the system it works in, with its inputs, outputs, whether it is protected, the sections of `template.yaml` it reads
and, for a parametrized one (roadmap ON3), its parameters with their choices from the draft's types and the signature
each choice gives; the native functions; the draft's flows, usable as subflows; its declared types; the roles its
flows and office use; and the starter parts a new template begins with, for a draft made before them. The palette
shows only this: a capability the platform does not register cannot be dragged.
"""

from __future__ import annotations

from itertools import product
from typing import Any, get_args

from ..flows.catalog import Capability, Catalog, Signature
from ..flows.definition import SCALAR_TYPES, Conclusion, HumanTask, definition_json_schema
from ..models.events import VERBS
from ..ontology.declaration import SCALAR_RANGES, Link, ObjectType, Ontology
from ..ontology.kernel import KERNEL_TYPES
from ..ontology.policies import PARAMETER_RANGES, PRINCIPALS
from ..ontology.schemas import type_json_schema
from .template_sections import NEEDS
from .template_store import STARTER_PARTS
from .templates import Template, template_model_profiles, template_office

#: Each node type, the class its schema is named by, and how it leaves (besides `on_limit` with `max_visits`).
NODE_TYPES = (
    ("human.task", "HumanTask", "decisions"),
    ("decision", "Decision", "conditions"),
    ("wait.timer", "WaitTimer", "next"),
    ("connector.call", "ConnectorCall", "ok_unknown_denied"),
    ("subflow", "Subflow", "outcomes"),
    ("native.step", "NativeStep", "next"),
    ("conclusion", "Conclusion", "none"),
)


def _signature(signature: Signature) -> dict[str, Any]:
    return {"inputs": dict(signature.inputs), "outputs": dict(signature.outputs), "optional": sorted(signature.optional)}


def _choices(parameter: str, ontology: Ontology) -> list[str]:
    if parameter == "type":
        return sorted(ontology.types)
    if parameter == "link":
        return sorted(ontology.links)
    if parameter == "classes":
        return sorted(ontology.choices)
    return []


def _parameters(capability: Capability, ontology: Ontology) -> list[dict[str, Any]]:
    """Each parameter with its choices; `state` depends on the chosen type, so it lists the states of each."""
    found = []
    for name in capability.parameters:
        if name == "state":
            found.append({"name": name, "depends_on": "type",
                          "choices": {key: list(spec.states) for key, spec in sorted(ontology.types.items())}})
        else:
            found.append({"name": name, "choices": _choices(name, ontology)})
    return found


def _variants(capability: Capability, ontology: Ontology) -> list[dict[str, Any]]:
    """The signature of every combination of a parametrized capability's choices that names something; a state
    comes with its type."""
    names = capability.parameters
    if "state" in names:
        combinations = [{"type": t, "state": s} for t, spec in sorted(ontology.types.items()) for s in spec.states]
    else:
        combinations = [dict(zip(names, values)) for values in product(*(_choices(n, ontology) for n in names))]
    found = []
    for params in combinations:
        try:
            signature = capability.derive(params, ontology)
        except ValueError:
            continue
        found.append({"params": params, **_signature(signature)})
    return found


def _system(capability: Capability) -> str:
    """The system a capability is grouped under: the first it writes to, else the first it reads."""
    written = [touch.system for touch in capability.touches if touch.access == "write"]
    return (written or [touch.system for touch in capability.touches] or [capability.connection])[0]


def _capability(key: str, capability: Capability, ontology: Ontology) -> dict[str, Any]:
    body: dict[str, Any] = {"key": key, "system": _system(capability), "connection": capability.connection,
                            "protected": capability.protected, "reads": capability.reads,
                            "verb": capability.verb, "object": capability.object,
                            "touches": [{"system": t.system, "access": t.access} for t in capability.touches],
                            "settings": list(NEEDS.get(key, ()))}
    if capability.derive is None:
        return body | {"parameters": [], **_signature(Signature(capability.inputs, capability.outputs,
                                                                capability.optional))}
    return body | {"parameters": _parameters(capability, ontology), "variants": _variants(capability, ontology)}


#: The closed choices of the template part forms (roadmap WB3): what the declarations accept, from their own loaders.
GRAMMAR: dict[str, list[str]] = {
    "kernel_types": sorted(KERNEL_TYPES), "scalar_ranges": list(SCALAR_RANGES),
    "containers": list(get_args(ObjectType.model_fields["container"].annotation)),
    "cardinalities": list(get_args(Link.model_fields["cardinality"].annotation)),
    "parameter_ranges": list(PARAMETER_RANGES), "principals": list(PRINCIPALS), "value_types": list(SCALAR_TYPES),
    "verbs": list(VERBS),
}


def _types(ontology: Ontology) -> list[dict[str, Any]]:
    """Each declared type, with the JSON Schema its objects are checked against (the types form shows it beside the
    type, roadmap WB3 step 1)."""
    return [{"key": key, "identifier": spec.identifier, "states": list(spec.states),
             "attributes": [{"name": name, "range": a.range, "required": a.required}
                            for name, a in spec.attributes.items()],
             "schema": type_json_schema(key, spec)}
            for key, spec in sorted(ontology.types.items())]


def _roles(template: Template, catalog: Catalog) -> list[str]:
    used = {node.role for definition in catalog.flows.values() for node in definition.nodes.values()
            if isinstance(node, HumanTask)}
    seated = {role for station in template_office(template).get("stations") or [] for role in station["roles"]}
    return sorted(used | seated)


def palette(template: Template, catalog: Catalog, libraries: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The palette of a draft, from the catalog its flows are checked against (`template_store.version_catalog`),
    with the published libraries' flows its subflows may call (roadmap MS6)."""
    schemas = definition_json_schema()["$defs"]
    ontology = catalog.ontology
    return {
        "node_types": [{"type": kind, "leaves_by": leaves, "schema": schemas[name]} for kind, name, leaves in NODE_TYPES],
        "definitions": {name: schema for name, schema in schemas.items()
                        if name not in {cls for _, cls, _ in NODE_TYPES}},
        "capabilities": [_capability(key, capability, ontology)
                         for key, capability in sorted(catalog.capabilities.items())],
        "functions": [{"key": key, "inputs": dict(f.inputs), "outputs": dict(f.outputs)}
                      for key, f in sorted(catalog.functions.items())],
        "flows": [{"id": d.id, "version": d.version, "title": d.title, "inputs": dict(d.inputs),
                   "outcomes": sorted({n.outcome for n in d.nodes.values() if isinstance(n, Conclusion)})}
                  for (called, _), d in sorted(catalog.flows.items()) if called == d.id],
        "libraries": libraries or [],
        "types": _types(ontology),
        "links": [{"key": key, "from": link.from_type, "to": link.to_type, "cardinality": link.cardinality}
                  for key, link in sorted(ontology.links.items())],
        "roles": _roles(template, catalog),
        "desks": [{"key": d["key"], "title": d.get("title", d["key"])} for d in template_office(template).get("desks") or []],
        "model_profiles": [{"key": key, "description": description}
                           for key, description in template_model_profiles(template).items()],
        "grammar": GRAMMAR,
        "starter": STARTER_PARTS,
    }
