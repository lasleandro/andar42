"""One declaration, three outputs (roadmap ON0 step 3): a declared type's JSON Schema (forms, the model's structured
output), its Pydantic model (the API and the object service validate attributes with it), and the value type each
attribute has in a flow (the validator, ON2).

Money is a decimal string ("1250.00"), never a float. A reference is the id of what it points to, as a string of
digits, as a flow passes references today.
"""

from __future__ import annotations

import json
from datetime import date
from functools import cache
from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, StrictBool, StrictFloat, StrictInt, StringConstraints, create_model

from .declaration import Attribute, ObjectType, Ontology, ref_target

TEXT_LIMIT = 2000
MONEY_PATTERN = r"^-?\d{1,15}(\.\d{1,2})?$"
ID_PATTERN = r"^[0-9]{1,18}$"
JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"


def value_type(attribute: Attribute) -> str:
    """The flow value type of an attribute: its range, with `ref<type>` kept as it is."""
    return attribute.range


def attribute_schema(attribute: Attribute) -> dict[str, Any]:
    """The JSON Schema of one attribute's value."""
    target = ref_target(attribute.range)
    if target is not None:
        schema: dict[str, Any] = {"type": "string", "pattern": ID_PATTERN, "x-ref": target}
    else:
        schema = {
            "text": {"type": "string", "maxLength": TEXT_LIMIT},
            "number": {"type": "number"},
            "date": {"type": "string", "format": "date"},
            "flag": {"type": "boolean"},
            "money": {"type": "string", "pattern": MONEY_PATTERN},
            "choice": {"type": "string", "enum": list(attribute.values)},
        }[attribute.range]
    if attribute.pattern:
        schema["pattern"] = attribute.pattern
    if attribute.description:
        schema["description"] = attribute.description
    return schema


def type_json_schema(key: str, spec: ObjectType) -> dict[str, Any]:
    """The JSON Schema of the attributes of an object of the type."""
    schema: dict[str, Any] = {
        "title": key,
        "type": "object",
        "properties": {name: attribute_schema(attribute) for name, attribute in spec.attributes.items()},
        "required": [name for name, attribute in spec.attributes.items() if attribute.required],
        "additionalProperties": False,
    }
    if spec.description:
        schema["description"] = spec.description
    return schema


def ontology_json_schema(ontology: Ontology) -> dict[str, Any]:
    """Every declared type of a template, under `$defs`, with the links and states beside them."""
    return {
        "$schema": JSON_SCHEMA_DIALECT,
        "$defs": {key: type_json_schema(key, spec) for key, spec in sorted(ontology.types.items())},
        "x-states": {key: list(spec.states) for key, spec in sorted(ontology.types.items()) if spec.states},
        "x-links": {key: {"from": link.from_type, "to": link.to_type, "cardinality": link.cardinality}
                    for key, link in sorted(ontology.links.items())},
    }


def python_type(attribute: Attribute) -> Any:
    """The Python type that validates one attribute's value."""
    if ref_target(attribute.range) is not None:
        return Annotated[str, StringConstraints(pattern=ID_PATTERN)]
    match attribute.range:
        case "text":
            return Annotated[str, StringConstraints(max_length=TEXT_LIMIT, pattern=attribute.pattern)]
        case "number":
            return Union[StrictInt, StrictFloat]
        case "date":
            return date
        case "flag":
            return StrictBool
        case "money":
            return Annotated[str, StringConstraints(pattern=MONEY_PATTERN)]
        case "choice":
            return Literal[tuple(attribute.values)]
    raise ValueError(f"no Python type for {attribute.range!r}")


class _Attributes(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


@cache
def _model(key: str, spec_json: str) -> type[BaseModel]:
    spec = ObjectType.model_validate_json(spec_json)
    fields: dict[str, Any] = {}
    for name, attribute in spec.attributes.items():
        kind = python_type(attribute)
        fields[name] = (kind, ...) if attribute.required else (Optional[kind], None)
    return create_model(f"Attributes_{key}", __base__=_Attributes, **fields)


def type_model(key: str, spec: ObjectType) -> type[BaseModel]:
    """The Pydantic model of the type's attributes, built once per declaration."""
    return _model(key, spec.model_dump_json(by_alias=True))


def ontology_schema_text(ontology: Ontology) -> str:
    """The text of a template's `ontology.schema.json`."""
    return json.dumps(ontology_json_schema(ontology), indent=2, ensure_ascii=False) + "\n"
