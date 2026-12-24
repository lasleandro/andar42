"""A template's declared types: `templates/<directory>/ontology.yaml` (roadmap ON0 step 2).

The file is a strict subset of LinkML's shape (classes as `types`, slots as `attributes` with a `range`, an
`identifier`, enums as `choice` with `values`), so LinkML tools can read it, without the dependency (D-ON1). A declared
type never adds a table or a column: its objects live in the platform's object tables (`models/objects.py`), their
attributes validated against the type's JSON Schema (`ontology/schemas.py`).

Ranges are the flow's value types plus `money` and `ref<type>`, where `type` is a kernel type (`ontology/kernel.py`) or
another declared type. A type relates to a kernel type only by a link, never by adding to it.
"""

from __future__ import annotations

import re
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

from .kernel import KERNEL_TYPES

Key = Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*$", max_length=63)]
#: The scalar ranges of an attribute; `choice` needs `values`.
SCALAR_RANGES = ("text", "number", "date", "flag", "money", "choice")
_REF = re.compile(r"^ref<([a-z](?:_?[a-z0-9])*)>$")
CARDINALITIES = ("one_to_one", "one_to_many", "many_to_one", "many_to_many")


def ref_target(range_: str) -> str | None:
    """The type a `ref<type>` range points to; None for a scalar range."""
    match = _REF.match(range_)
    return match.group(1) if match else None


class _Shape(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Attribute(_Shape):
    """One attribute of a type. `pattern` applies to text; `values` lists a choice's options."""

    range: str
    required: bool = False
    description: str = Field(default="", max_length=500)
    pattern: str | None = None
    values: list[Key] = Field(default_factory=list)

    @model_validator(mode="after")
    def _known_range(self) -> Attribute:
        if self.range not in SCALAR_RANGES and ref_target(self.range) is None:
            raise ValueError(f"unknown range {self.range!r}")
        if (self.range == "choice") != bool(self.values):
            raise ValueError("a choice lists its values, and only a choice does")
        if self.pattern is not None:
            if self.range != "text":
                raise ValueError("only a text attribute has a pattern")
            try:
                re.compile(self.pattern)
            except re.error:
                raise ValueError("the pattern is not a regular expression") from None
        return self


class ObjectType(_Shape):
    """A business type of the template. `container` says where its objects live: in one case, or across the
    project's cases (a client, a supplier). `identifier` names the attribute that makes an object unique in its
    project (a supplier's tax id); a type without one is identified by its objects' ids only. `states` and `initial`
    give it a life cycle, and `transitions` (as Frappe's workflow states) the moves allowed from each state; without
    it, any declared state may follow any other. `restricted_to` limits who sees its objects to the named access roles
    (D-ON7)."""

    description: str = Field(default="", max_length=500)
    container: Literal["case", "project"] = "case"
    identifier: Key | None = None
    attributes: dict[Key, Attribute] = Field(min_length=1)
    states: list[Key] = Field(default_factory=list)
    initial: Key | None = None
    transitions: dict[Key, list[Key]] = Field(default_factory=dict)
    restricted_to: list[Key] = Field(default_factory=list)

    @model_validator(mode="after")
    def _consistent(self) -> ObjectType:
        if self.identifier is not None:
            identifier = self.attributes.get(self.identifier)
            if identifier is None or not identifier.required:
                raise ValueError("the identifier must be a required attribute")
            if identifier.range not in ("text", "number"):
                raise ValueError("the identifier must be a text or a number")
        if len(set(self.states)) != len(self.states):
            raise ValueError("states repeat")
        if bool(self.states) != (self.initial is not None):
            raise ValueError("states and initial go together")
        if self.initial is not None and self.initial not in self.states:
            raise ValueError("initial must be one of the states")
        named = set(self.transitions) | {state for targets in self.transitions.values() for state in targets}
        if not named <= set(self.states):
            raise ValueError(f"transitions name states the type does not have: {sorted(named - set(self.states))}")
        return self

    def allows(self, current: str | None, target: str) -> bool:
        """Whether an object in `current` may move to `target`."""
        if target not in self.states:
            return False
        return not self.transitions or target in self.transitions.get(current or "", [])


class Link(_Shape):
    """A typed relation from a declared type to a declared or kernel type. `many_to_one`: many sources, one target
    each (many invoices of one case)."""

    from_type: Key = Field(alias="from")
    to_type: Key = Field(alias="to")
    cardinality: Literal["one_to_one", "one_to_many", "many_to_one", "many_to_many"]
    description: str = Field(default="", max_length=500)


class ChoiceList(_Shape):
    """A closed list of classes, each with what it means (roadmap MS3, after LinkML's `enums` with their
    `permissible_values`): what `entry.classify` puts a message in. The description of each value is what the model is
    told it means."""

    description: str = Field(default="", max_length=500)
    values: dict[Key, Annotated[str, StringConstraints(max_length=500)]] = Field(min_length=2, max_length=50)


class Ontology(_Shape):
    """The types, links and choice lists one template declares."""

    types: dict[Key, ObjectType] = Field(default_factory=dict)
    links: dict[Key, Link] = Field(default_factory=dict)
    choices: dict[Key, ChoiceList] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _references(self) -> Ontology:
        problems = []
        known = set(self.types) | set(KERNEL_TYPES)
        problems += [f"type {key!r} has the name of a kernel type" for key in self.types if key in KERNEL_TYPES]
        for key, spec in self.types.items():
            for name, attribute in spec.attributes.items():
                target = ref_target(attribute.range)
                if target is not None and target not in known:
                    problems.append(f"{key}.{name} refers to {target!r}, which is not a type")
        for key, link in self.links.items():
            if link.from_type not in self.types:
                problems.append(f"link {key!r} starts at {link.from_type!r}, which is not a declared type")
            if link.to_type not in known:
                problems.append(f"link {key!r} goes to {link.to_type!r}, which is not a type")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def type_keys(self) -> set[str]:
        """Every type a reference may point to here: the kernel's and the declared ones."""
        return set(self.types) | set(KERNEL_TYPES)


EMPTY = Ontology()


class OntologyError(ValueError):
    """The text is not an ontology declaration. `problems` says where and why."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def parse_ontology(text: str) -> Ontology:
    """The declaration in a YAML text, or `OntologyError`."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        raise OntologyError(["not YAML"]) from None
    try:
        return Ontology.model_validate(data or {})
    except ValidationError as exc:
        raise OntologyError([f"{'.'.join(str(part) for part in error['loc']) or 'ontology'}: {error['msg']}"
                             for error in exc.errors()]) from None
