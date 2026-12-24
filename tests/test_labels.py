"""One resolver for a project's words (roadmap WB5 step 3, WB6): the tenant's label, then the template's word, then
the platform's, per locale; what a tenant may rename and how a label is checked; and the surfaces that must read
words through it."""

from __future__ import annotations

import functools
import re
from pathlib import Path

import pytest
from backend.app.flows.registry import PRODUCT_CATALOG
from backend.app.models import Project
from backend.app.services import labels
from backend.app.services.labels import Words

ROOT = Path(__file__).resolve().parents[1]


def _project(**settings) -> Project:
    return Project(tenant_id=1, project_key="oficios", name="Ofícios e controladoria", template_key="oficios",
                   template_version="1", settings=settings)


def test_labels_capability_words_cover_the_product_catalog():
    assert set(labels.CAPABILITY_WORDS) == set(PRODUCT_CATALOG.capabilities)
    assert all(set(words) == {"pt-BR", "en-US"} and all(words.values()) for words in labels.CAPABILITY_WORDS.values())


@pytest.mark.parametrize("kind, key, pt, en", [
    ("function", "controladoria", "Controladoria", "Controladoria"),
    ("decision", "approved", "Aprovar e enviar", "Approve and send"),
    ("capability", "draft.prepare", "preparar a minuta", "prepare the draft"),    # the template's words
    ("capability", "object.create", "criar um registro", "create a record"),     # the platform's
    ("term", "oficio", "o ofício", "the official letter"),
    ("milestone", "respondido", "Respondido", "Answered"),
])
def test_labels_words_template_then_platform_in_each_locale(kind, key, pt, en):
    project = _project()
    assert (getattr(Words(project, "pt-BR"), kind)(key), getattr(Words(project, "en-US"), kind)(key)) == (pt, en)


def test_labels_words_override_applies_only_in_its_locale():
    project = _project(labels={"term.oficio": {"pt-BR": "a notificação"}, "decision.approved": {"en-US": "Ship it"}})
    assert (Words(project, "pt-BR").term("oficio"), Words(project, "en-US").term("oficio")) == (
        "a notificação", "the official letter")
    assert (Words(project, "pt-BR").decision("approved"), Words(project, "en-US").decision("approved")) == (
        "Aprovar e enviar", "Ship it")


def test_labels_desk_override_applies_in_every_locale():
    project = _project(labels={"desk.controladoria": {"*": "Prazos e controle"}})
    assert labels.desk_title(project, "controladoria", "Controladoria") == "Prazos e controle"
    assert labels.desk_title(project, "recepcao", "Recepção") == "Recepção"


def test_labels_bundle_lists_functions_decisions_and_capabilities():
    bundle = Words(_project(labels={"function.redacao": {"pt-BR": "Escrita"}}), "pt-BR").bundle()
    assert bundle["functions"] == {"controladoria": "Controladoria", "conflitos": "Conflitos", "redacao": "Escrita"}
    assert bundle["decisions"]["sent_by_hand"] == "Foi enviado à mão"
    assert set(bundle["capabilities"]) == set(labels.CAPABILITY_WORDS)
    assert bundle["nouns"] == {"draft": "minuta"}  # the term's article left out, for a screen's name


def test_labels_noun_follows_the_offices_term_and_the_locale():
    renamed = _project(labels={"term.minuta": {"pt-BR": "o rascunho"}})
    assert Words(renamed, "pt-BR").noun("draft") == "rascunho"
    assert Words(renamed, "en-US").noun("draft") == "draft"
    assert Words(_project(), "pt-BR").noun("send") is None


def test_labels_catalog_lists_only_renamable_words_with_their_forms():
    entries = {entry["key"]: entry for entry in labels.catalog(_project(), "pt-BR")}
    assert {entry["kind"] for entry in entries.values()} == {"project", "term", "function", "desk", "decision", "milestone"}
    assert (entries["term.oficio"]["form"], entries["term.casos"]["form"]) == ("article", "plain")
    assert entries["desk.controladoria"] | {"localized": False} == entries["desk.controladoria"]
    assert entries["project.name"]["default"] == "Ofícios e controladoria"


@pytest.mark.parametrize("key, text, reason", [
    ("desk.nowhere", "Mesa", "unknown"),
    ("term.casos", "x" * (labels.MAX_LABEL + 1), "length"),
    ("term.casos", "   ", "length"),
    ("term.casos", "casos\u0007", "control"),
    ("term.oficio", "notificação", "article"),
])
def test_labels_set_labels_refused_changes_nothing(key, text, reason):
    project = _project()
    with pytest.raises(labels.LabelRefused) as refused:
        labels.set_labels(project, "pt-BR", {"function.redacao": "Escrita", key: text})
    assert refused.value.reason == reason and labels.overrides(project) == {}


def test_labels_set_labels_markup_is_kept_as_text():
    project = _project()
    labels.set_labels(project, "pt-BR", {"term.casos": "<b>processos</b>"})
    assert Words(project, "pt-BR").term("casos") == "<b>processos</b>"


def test_labels_set_labels_reset_returns_to_the_template_and_reports_each_change():
    project = _project()
    assert labels.set_labels(project, "pt-BR", {"term.oficio": "a notificação", "project.name": "Notificações"}) == [
        {"key": "term.oficio", "from": "o ofício", "to": "a notificação"},
        {"key": "project.name", "from": "Ofícios e controladoria", "to": "Notificações"}]
    assert project.name == "Notificações"
    assert labels.set_labels(project, "pt-BR", {"term.oficio": "o ofício", "project.name": None}) == [
        {"key": "term.oficio", "from": "a notificação", "to": "o ofício"},
        {"key": "project.name", "from": "Notificações", "to": "Ofícios e controladoria"}]
    assert labels.overrides(project) == {} and project.name == "Ofícios e controladoria"


#: The readers of a template's words in a locale: only the resolver (and the module that parses the file) call them.
WORD_READERS = re.compile(r"(?<![.\w])(term_label|node_phrase|decision_phrase|attribute_label|state_label|link_label|"
                          r"milestone_label|template_vocabulary)\(")
RESOLVER = {"services/labels.py", "services/event_vocabulary.py", "services/templates.py"}


@functools.cache
def _readers() -> dict[str, int]:
    platform = ROOT / "backend" / "app"
    found = {path.relative_to(platform).as_posix(): len(WORD_READERS.findall(path.read_text(encoding="utf-8")))
             for path in platform.rglob("*.py")}
    return {path: count for path, count in found.items() if count and path not in RESOLVER}


def test_labels_surfaces_read_words_through_the_resolver():
    assert _readers() == {}, "read template words through services/labels.py (Words), so tenant labels reach them"


@pytest.mark.postgres
def test_labels_words_route_gives_each_project_its_words(api_client, make_member, add_project):
    tenant, _, headers = make_member(("settings_admin",))
    project_id = add_project(tenant)
    _, _, stranger = make_member(("settings_admin",))
    data = api_client.get("/api/v1/words?locale=en-US", headers=headers).json()["data"]
    assert data["projects"][str(project_id)]["functions"]["redacao"] == "Drafting"
    assert data["capabilities"]["object.create"] == "create a record"
    assert api_client.get("/api/v1/words", headers=stranger).json()["data"]["projects"] == {}
