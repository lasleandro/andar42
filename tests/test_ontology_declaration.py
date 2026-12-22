"""The ontology's contract (roadmap ON0): kernel types, a template's `ontology.yaml`, and the outputs of a declaration."""

from __future__ import annotations

import pytest
import yaml
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from backend.app.models.events import OBJECT_TYPES
from backend.app.ontology.declaration import OntologyError, parse_ontology
from backend.app.ontology.kernel import KERNEL_LINKS, KERNEL_TYPES
from backend.app.ontology.schemas import type_json_schema, type_model
from backend.app.services import event_vocabulary
from backend.app.services.extraction import fields_of
from backend.app.services.templates import TEMPLATES, template_ontology, template_settings
from scripts.export_ontology_schema import schema_files

INVOICE = """
types:
  invoice:
    container: case
    identifier: number
    attributes:
      number: {range: text, required: true}
      supplier: {range: ref<supplier>, required: true}
      amount: {range: money, required: true}
      due_on: {range: date}
      kind: {range: choice, values: [service, goods]}
    states: [received, approved, paid]
    initial: received
  supplier:
    container: project
    identifier: tax_id
    attributes:
      tax_id: {range: text, required: true, pattern: '^\\d{14}$'}
      name: {range: text, required: true}
links:
  invoice_of_case: {from: invoice, to: case, cardinality: many_to_one}
"""


def test_kernel_types_match_event_object_types_and_links():
    assert set(OBJECT_TYPES) - {"object"} == set(KERNEL_TYPES)
    for link in KERNEL_LINKS:
        assert link.from_type in KERNEL_TYPES and link.to_type in KERNEL_TYPES


def test_parse_ontology_valid_declaration_returns_types_and_links():
    ontology = parse_ontology(INVOICE)

    assert set(ontology.types) == {"invoice", "supplier"}
    assert ontology.links["invoice_of_case"].to_type == "case"
    assert ontology.types["invoice"].initial == "received"


@pytest.mark.parametrize("change, message", [
    (lambda d: d["types"]["invoice"]["attributes"]["amount"].update(range="currency"), "unknown range"),
    (lambda d: d["links"].update(bad={"from": "invoice", "to": "nothing", "cardinality": "many_to_one"}), "not a type"),
    (lambda d: d["links"].update(bad={"from": "case", "to": "invoice", "cardinality": "many_to_one"}),
     "not a declared type"),
    (lambda d: d["types"]["invoice"].pop("initial"), "states and initial go together"),
    (lambda d: d["types"]["invoice"].update(initial="lost"), "initial must be one of the states"),
    (lambda d: d["types"]["invoice"]["attributes"]["number"].update(required=False), "identifier must be a required"),
    (lambda d: d["types"].update(case={"attributes": {"x": {"range": "text"}}}), "name of a kernel type"),
    (lambda d: d["types"]["invoice"]["attributes"]["supplier"].update(range="ref<vendor>"), "not a type"),
    (lambda d: d["types"]["invoice"]["attributes"]["kind"].pop("values"), "a choice lists its values"),
    (lambda d: d["types"]["invoice"]["attributes"]["amount"].update(pattern="x"), "only a text attribute"),
])
def test_parse_ontology_wrong_declaration_is_refused(change, message):
    data = yaml.safe_load(INVOICE)
    change(data)

    with pytest.raises(OntologyError) as refused:
        parse_ontology(yaml.safe_dump(data))

    assert message in str(refused.value)


def test_type_outputs_valid_object_accepted_missing_required_refused():
    spec = parse_ontology(INVOICE).types["invoice"]
    schema, model = type_json_schema("invoice", spec), type_model("invoice", spec)
    good = {"number": "NF-1", "supplier": "12", "amount": "1250.00", "due_on": "2027-01-10", "kind": "goods"}

    assert not list(Draft202012Validator(schema).iter_errors(good))
    assert model.model_validate(good).amount == "1250.00"
    for bad in ({k: v for k, v in good.items() if k != "amount"}, good | {"amount": 12.5}, good | {"extra": "x"}):
        assert list(Draft202012Validator(schema).iter_errors(bad))
        with pytest.raises(ValidationError):
            model.model_validate(bad)


@pytest.mark.parametrize("key", sorted(TEMPLATES))
def test_template_samples_valid_against_their_types(key):
    path = TEMPLATES[key].path / "samples" / "objects.yaml"
    ontology = template_ontology(key)
    if not ontology.types:
        pytest.skip("the template declares no type")
    samples = yaml.safe_load(path.read_text(encoding="utf-8"))

    for type_key, objects in samples.items():
        validator = Draft202012Validator(type_json_schema(type_key, ontology.types[type_key]))
        for sample in objects:
            assert not list(validator.iter_errors(sample)), (type_key, sample)


def test_oficios_ontology_same_fields_as_extraction_settings():
    oficio = template_ontology("oficios").types["oficio"]
    fields = fields_of(template_settings("oficios"))

    assert [(f.name, f.description, f.required) for f in fields] == [
        (name, attribute.description, attribute.required) for name, attribute in oficio.attributes.items()]


def test_ontology_problems_templates_words_complete():
    assert {key: event_vocabulary.ontology_problems(key) for key in TEMPLATES} == {key: [] for key in TEMPLATES}


def test_ontology_problems_missing_words_listed(monkeypatch):
    monkeypatch.setattr(event_vocabulary, "template_ontology", lambda key: parse_ontology(INVOICE))
    words = {"terms": {"nota": {}}, "objects": {"types": {
        "invoice": {"term": "nota", "attributes": {"number": {"pt-BR": "Número"}}},
        "employee": {"term": "nota"}}}}
    monkeypatch.setattr(event_vocabulary, "vocabulary", lambda key: words)

    found = event_vocabulary.ontology_problems("x")

    assert "type 'supplier' has no term" in found
    assert "attribute of invoice 'number' has no words" in found  # en-US is missing
    assert "state of invoice 'paid' has no words" in found
    assert "the vocabulary names type 'employee', which the ontology does not declare" in found
    assert "link 'invoice_of_case' has no words" in found


def test_ontology_schema_files_in_step():
    for path, text in schema_files().items():
        assert path.read_text(encoding="utf-8") == text, "run scripts/export_ontology_schema.py"
