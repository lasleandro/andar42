"""The office's events: the contract, the one writer, the template's vocabulary (roadmap EV0)."""

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from backend.app.flows.definition import parse_definition
from backend.app.flows.registry import PRODUCT_CATALOG
from backend.app.models import OfficeEvent
from backend.app.services import event_vocabulary, office_events
from backend.app.services.office_events import (SYSTEM, Actor, OfficeEventConventionError, agent, external, member,
                                                record_office_event)
from backend.app.services.templates import template_flows
from workspace_tenant import Installed

OFICIOS_FLOW = parse_definition(template_flows("oficios")["oficio_intake"])


@pytest.mark.parametrize("actor, verb, object_type, term, details", [
    (SYSTEM, "filed", "document", None, None),                       # a tool's verb, not a generic one
    (SYSTEM, "stored", "folder", None, None),                        # an unknown object type
    (Actor("robot", ref="x"), "stored", "document", None, None),     # an unknown actor kind
    (Actor("member"), "decided", "task", None, None),                # a member without a user
    (Actor("agent"), "stored", "document", None, None),              # an agent without a desk
    (Actor("system", user_id=1), "stored", "document", None, None),  # the platform with a user
    (agent("arquivo"), "stored", "document", "pasta_secreta", None),  # a term the template does not declare
    (SYSTEM, "stored", "document", None, {"nested": [{"Token": "x"}]}),
])
def test_validate_event_breaking_the_contract_is_refused(actor, verb, object_type, term, details):
    with pytest.raises(OfficeEventConventionError):
        office_events._validate(actor, verb, object_type, "oficios", term, details)


@pytest.mark.parametrize("actor", [member(7), agent("arquivo"), external("entry:3"), SYSTEM])
def test_validate_event_conforming_event_passes(actor):
    office_events._validate(actor, "stored", "document", "oficios", "oficio", {"visit": 1})


def test_vocabulary_problems_oficios_template_agrees_with_its_flow():
    assert event_vocabulary.problems("oficios", OFICIOS_FLOW, PRODUCT_CATALOG.capabilities) == []


def test_vocabulary_problems_names_a_place_the_node_does_not_touch_or_does_not_declare(monkeypatch):
    """Roadmap RA0 step 4: `where` names declared terms in systems the node's capability touches."""
    words = {"terms": {"pasta": {"pt-BR": "pasta"}}, "sources": {}, "flows": {"oficio_intake": {"nodes": {
        "file": {"where": {"gmail": "pasta"}}, "register": {"where": "planilha"}, "triage": {"where": "pasta"}}}}}
    monkeypatch.setattr(event_vocabulary, "vocabulary", lambda key: words)
    found = event_vocabulary.problems("oficios", OFICIOS_FLOW, PRODUCT_CATALOG.capabilities)
    assert len(found) == 3
    assert any("'gmail'" in p for p in found) and any("'planilha'" in p for p in found)
    assert any("'triage'" in p and "no capability" in p for p in found)


@pytest.mark.parametrize("node, system, term", [("file", "drive", "pasta_caso"), ("extract", "model", "modelo_escritorio"),
                                                ("extract", "drive", "pasta_caso"), ("triage", "andar42", None)])
def test_node_place_names_the_term_of_each_system(node, system, term):
    assert event_vocabulary.node_place("oficios", "oficio_intake", node, system) == term


def test_vocabulary_problems_names_missing_node_decision_and_term(monkeypatch):
    words = {"terms": {"oficio": {"pt-BR": "o ofício"}}, "sources": {}, "flows": {"oficio_intake": {
        "nodes": {"nowhere": {"term": "oficio"}, "file": {"term": "pasta"}},
        "decisions": {"conflict.maybe": {"pt-BR": "talvez"}, "propose.ok": {"pt-BR": "ok"}}}}}
    monkeypatch.setattr(event_vocabulary, "vocabulary", lambda key: words)
    found = event_vocabulary.problems("oficios", OFICIOS_FLOW)
    assert len(found) == 4
    assert any("'nowhere'" in p for p in found) and any("'pasta'" in p for p in found)
    assert any("'conflict.maybe'" in p for p in found) and any("'propose.ok'" in p for p in found)


@pytest.mark.parametrize("locale, expected", [("pt-BR", "arquivou o ofício na pasta do caso"),
                                              ("en-US", "filed the letter in the case folder"),
                                              ("fr-FR", "arquivou o ofício na pasta do caso")])
def test_node_phrase_in_reader_locale_falls_back_to_portuguese(locale, expected):
    assert event_vocabulary.node_phrase("oficios", "oficio_intake", "file", locale) == expected


def test_decision_phrase_missing_is_none_so_platform_label_applies():
    assert event_vocabulary.decision_phrase("oficios", "oficio_intake", "conflict", "cleared", "pt-BR") == "aprovou a continuidade"
    assert event_vocabulary.decision_phrase("oficios", "oficio_intake", "conflict", "unknown", "pt-BR") is None
    assert event_vocabulary.decision_phrase(None, "oficio_intake", "conflict", "cleared", "pt-BR") is None


def test_desk_of_node_names_its_desk_and_none_outside_the_office():
    assert office_events.desk_of("oficios", "file") == "arquivo"
    assert office_events.node_actor("oficios", "file") == agent("arquivo")
    assert office_events.node_actor("oficios", "nowhere") == SYSTEM
    assert office_events.node_actor(None, "file") == SYSTEM


@pytest.fixture
def installed(pg_engine, make_member):
    return Installed(pg_engine, make_member)


@pytest.mark.postgres
def test_record_office_event_commits_and_rolls_back_with_the_change(installed):
    with installed.db() as db:
        record_office_event(db, tenant_id=installed.tenant, project_id=installed.project, actor=agent("arquivo"),
                            verb="stored", object_type="document", object_id="doc-1", term_key="oficio")
        db.rollback()
    with installed.db() as db:
        assert db.scalar(select(func.count()).select_from(OfficeEvent)) == 0
        record_office_event(db, tenant_id=installed.tenant, project_id=installed.project, actor=agent("arquivo"),
                            verb="stored", object_type="document", object_id="doc-1", term_key="oficio")
        db.commit()
    with installed.db() as db:
        event = db.scalars(select(OfficeEvent)).one()
        assert (event.actor_kind, event.actor_ref, event.verb, event.term_key) == ("agent", "arquivo", "stored", "oficio")


@pytest.mark.postgres
@pytest.mark.parametrize("statement", ["UPDATE office_events SET verb = 'closed'", "DELETE FROM office_events"])
def test_office_events_application_role_cannot_change_or_remove_rows(installed, statement):
    with installed.db() as db:
        record_office_event(db, tenant_id=installed.tenant, project_id=installed.project, actor=SYSTEM,
                            verb="completed", object_type="run", object_id=1)
        db.commit()
    with installed.db() as db, pytest.raises(DBAPIError, match="permission denied"):
        db.execute(text(statement))


@pytest.mark.postgres
def test_office_events_check_constraint_refuses_a_verb_outside_the_contract(installed):
    with installed.db() as db, pytest.raises(DBAPIError, match="ck_office_events_verb"):
        db.execute(text("INSERT INTO office_events (tenant_id, project_id, actor_kind, verb, object_type, details, "
                        "occurred_at) VALUES (:t, :p, 'system', 'filed', 'document', '{}', now())"),
                   {"t": installed.tenant, "p": installed.project})
