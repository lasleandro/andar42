"""The generic capabilities on declared objects (roadmap ON3 step 2): one set for every template.

Each is parametrized (`sheet.write_object` too, the one that writes outside): a node names the declared type (`params: {type: invoice}`), the link or the state it acts on,
and the capability's signature follows from the template's declaration. So `object.create` with `type: invoice`
takes the invoice's attributes as inputs (its required ones required) and gives a `ref<invoice>`. Their connectors are
`services/object_actions.py`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..ontology.declaration import ObjectType, Ontology, ref_target
from .catalog import INTERNAL, MODEL_SYSTEM, WORKSPACE, Capability, Signature, Touch


def _type(params: Mapping[str, Any], ontology: Ontology) -> tuple[str, ObjectType]:
    key = params["type"]
    spec = ontology.types.get(key)
    if spec is None:
        raise ValueError(f"{key!r} is not a declared type")
    return key, spec


def _attributes(spec: ObjectType) -> dict[str, str]:
    return {name: attribute.range for name, attribute in spec.attributes.items()}


def _create(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    key, spec = _type(params, ontology)
    optional = frozenset(name for name, attribute in spec.attributes.items() if not attribute.required)
    return Signature(_attributes(spec), {"object": f"ref<{key}>"}, optional)


def _find(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    key, spec = _type(params, ontology)
    if spec.identifier is None:
        raise ValueError(f"a {key} has no identifier to find it by")
    return Signature({"identifier": spec.attributes[spec.identifier].range}, {"found": "flag", "object": f"ref<{key}>"})


def _revise(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    key, spec = _type(params, ontology)
    return Signature({"object": f"ref<{key}>"} | _attributes(spec), {}, frozenset(spec.attributes))


def _transition(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    key, spec = _type(params, ontology)
    if params["state"] not in spec.states:
        raise ValueError(f"a {key} has no state {params['state']!r}")
    return Signature({"object": f"ref<{key}>"}, {})


def _link(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    link = ontology.links.get(params["link"])
    if link is None:
        raise ValueError(f"{params['link']!r} is not a declared link")
    return Signature({"object": f"ref<{link.from_type}>", "target": f"ref<{link.to_type}>"}, {})


def _choice_values(spec: ObjectType) -> dict[str, frozenset[str]]:
    """The values of each `choice` attribute, for the decisions that read it."""
    return {name: frozenset(attribute.values) for name, attribute in spec.attributes.items() if attribute.values}


def _read(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    key, spec = _type(params, ontology)
    required = {name: attribute.range for name, attribute in spec.attributes.items() if attribute.required}
    return Signature({"object": f"ref<{key}>"}, required, choices=_choice_values(spec))


def _write(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    key, spec = _type(params, ontology)
    if spec.identifier is None:
        raise ValueError(f"a {key} has no identifier to key its row by")
    return Signature({"object": f"ref<{key}>"}, {})


#: The outputs `entry.extract` gives besides the type's attributes.
_ENTRY_EXTRACT_OUTPUTS = {"outcome": "text", "extraction": "external"}


def _entry_extract(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    """The entry read before its case (roadmap MS2): each attribute the model can read becomes an output, set when it
    was found with its excerpt and fits its type, empty otherwise."""
    key, spec = _type(params, ontology)
    readable = {name: attribute.range for name, attribute in spec.attributes.items()
                if ref_target(attribute.range) is None}
    clash = sorted(set(readable) & set(_ENTRY_EXTRACT_OUTPUTS))
    if clash:
        raise ValueError(f"a {key} has attributes named like the extraction's own outputs: {', '.join(clash)}")
    return Signature({"entry": "ref<entry>"}, _ENTRY_EXTRACT_OUTPUTS | readable, choices=_choice_values(spec))


def _entry_classify(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    """The entry put in one class of a declared choice list (roadmap MS3): `class` is one of its values, or empty
    when the model's answer is a doubt."""
    key = params["classes"]
    classes = ontology.choices.get(key)
    if classes is None:
        raise ValueError(f"{key!r} is not a declared choice list")
    outputs = {"class": "choice", "excerpt": "text", "outcome": "text", "classification": "external"}
    return Signature({"entry": "ref<entry>"}, outputs, choices={"class": frozenset(classes.values)})


def _extract(params: Mapping[str, Any], ontology: Ontology) -> Signature:
    key, _ = _type(params, ontology)
    return Signature({}, {"outcome": "text", "extraction": "external", "object": f"ref<{key}>"})


_RECORDS = (Touch("andar42"),)

OBJECT_CAPABILITIES: dict[str, Capability] = {
    "object.create": Capability(INTERNAL, verb="created", object="object", touches=_RECORDS,
                                parameters=("type",), derive=_create),
    "object.find": Capability(INTERNAL, reads=True, verb="proposed", object="object",
                              touches=(Touch("andar42", "read"),), parameters=("type",), derive=_find),
    "object.revise": Capability(INTERNAL, verb="updated", object="object", touches=_RECORDS,
                                parameters=("type",), derive=_revise),
    "object.transition": Capability(INTERNAL, verb="updated", object="object", touches=_RECORDS,
                                    parameters=("type", "state"), derive=_transition),
    "object.link": Capability(INTERNAL, verb="linked", object="object", touches=_RECORDS,
                              parameters=("link",), derive=_link),
    # The object's required values, for the flow to use (roadmap ON7, gap G1); `denied` while one is missing.
    "object.read": Capability(INTERNAL, reads=True, verb="validated", object="object",
                              touches=(Touch("andar42", "read"),), parameters=("type",), derive=_read),
    # The object's row in the project's register sheet, keyed by its identifier (roadmap ON7, gap G2). Protected:
    # the approval covers the object's values as they are when it is approved.
    "sheet.write_object": Capability(WORKSPACE, protected=True, verb="recorded", object="object",
                                     touches=(Touch("sheets"),), parameters=("type",), derive=_write),
    # Reads the case's released documents with the tenant's model; proposes the type's attributes with evidence.
    "object.extract": Capability(WORKSPACE, reads=True, verb="extracted", object="object",
                                 touches=(Touch("drive", "read"), Touch(MODEL_SYSTEM, "read")),
                                 parameters=("type",), derive=_extract),
    # Reads one entry's message and attachments with the tenant's model before any case (roadmap MS2); gives each
    # value found as an output of the flow. Nothing read is stored but the evidence.
    "entry.extract": Capability(WORKSPACE, reads=True, verb="extracted", object="entry",
                                touches=(Touch("gmail", "read"), Touch(MODEL_SYSTEM, "read")),
                                parameters=("type",), derive=_entry_extract),
    # Puts one entry in a class of a declared list with the tenant's model, before any case (roadmap MS3). An answer
    # outside the list, or an excerpt not found in the original, is a doubt: `class` stays empty.
    "entry.classify": Capability(WORKSPACE, reads=True, verb="proposed", object="entry",
                                 touches=(Touch("gmail", "read"), Touch(MODEL_SYSTEM, "read")),
                                 parameters=("classes",), derive=_entry_classify),
}


def acted_type(capability: str, params: Mapping[str, Any], ontology: Ontology) -> str | None:
    """The declared type a call acts on: its `type`, or its link's source type."""
    if "type" in params:
        return params["type"]
    link = ontology.links.get(params.get("link", ""))
    return link.from_type if link else None
