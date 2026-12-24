"""Templates as data (roadmap WB0): a version is checked as a whole, the repository's folders seed the platform's
tables, row-level security keeps a private template to its tenant, a published version is frozen, and only platform
operators reach the API."""

from __future__ import annotations

import json
import uuid

import pytest
import yaml
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_platform_context, set_tenant_context
from backend.app.models import PlatformEvent, Project, StoredTemplate, TemplateVersion
from backend.app.services import template_store, templates
from backend.app.services.templates import TEMPLATES
from scripts import seed_templates

pg = pytest.mark.postgres


def _files(key: str = "oficios") -> dict[str, str]:
    return dict(TEMPLATES[key].files)


def _with_yaml(files: dict[str, str], name: str, change) -> dict[str, str]:
    data = yaml.safe_load(files[name])
    change(data)
    return files | {name: yaml.safe_dump(data, allow_unicode=True, sort_keys=False)}


# ── Checking a version as a whole (step 3) ──────────────────────────────────


@pytest.mark.parametrize("key", sorted(TEMPLATES))
def test_template_problems_repository_template_has_none(key):
    assert template_store.problems(_files(key), key, TEMPLATES[key].version) == []


def test_template_problems_vocabulary_naming_a_missing_node_is_refused_with_rule_vocabulary():
    files = _with_yaml(_files(), "vocabulary.yaml",
                       lambda v: v["flows"]["oficio_intake"]["nodes"].update({"ghost": {"term": "oficio"}}))

    found = template_store.problems(files, "oficios", "1")

    assert [(p["rule"], p["file"]) for p in found] == [("vocabulary", "vocabulary.yaml")]
    assert "ghost" in found[0]["detail"]


@pytest.mark.parametrize("change, detail", [
    (lambda v: v["functions"].update({"ghost": {"pt-BR": "Fantasma", "en-US": "Ghost"}}), "function 'ghost'"),
    (lambda v: v["decisions"].update({"ghost": {"pt-BR": "Fantasma", "en-US": "Ghost"}}), "decision 'ghost'"),
    (lambda v: v["capabilities"].update({"ghost.call": {"pt-BR": "x", "en-US": "x"}}), "capability 'ghost.call'"),
    (lambda v: v["decisions"].update({"approved": {"pt-BR": "Aprovar"}}), "every locale"),
    (lambda v: v["kernel"].update({"invoice": "minuta"}), "kernel type 'invoice'"),
    (lambda v: v["kernel"].update({"draft": "ghost"}), "term 'ghost'"),
])
def test_template_problems_screen_words_must_match_the_flows(change, detail):
    """The words the screens show by key (roadmap WB5)."""
    found = template_store.problems(_with_yaml(_files(), "vocabulary.yaml", change), "oficios", "1")
    assert [p["rule"] for p in found] == ["vocabulary"] and detail in found[0]["detail"]


@pytest.mark.parametrize("files, rule", [
    (lambda f: f | {"template.yaml": f["template.yaml"].replace('version: "1"', 'version: "2"')}, "template"),
    (lambda f: _with_yaml(f, "office.yaml", lambda o: o["desks"][0]["nodes"].append("ghost")), "office"),
    (lambda f: f | {"ontology.yaml": "types: {Bad: {}}"}, "ontology"),
    (lambda f: f | {"flows/oficio_intake.yaml": "id: oficio_intake\n"}, "schema"),
])
def test_template_problems_each_part_is_checked(files, rule):
    assert rule in {p["rule"] for p in template_store.problems(files(_files()), "oficios", "1")}


@pytest.mark.parametrize("change, detail", [
    (lambda s: s.pop("drafting"), "oficio_intake.prepare_draft (draft.prepare) reads drafting, which is missing"),
    (lambda s: s.pop("link"), "every template has link"),
    (lambda s: s["deadlines"].update(cutoff="25:00"), "deadlines.cutoff: an hour as HH:MM"),
    (lambda s: s["deadlines"].update(timezone="Mars/Base"), "deadlines.timezone: Mars/Base is not a time zone"),
    (lambda s: s["alerts"].update(holder_rol="x"), "alerts.holder_rol: Extra inputs are not permitted"),
    (lambda s: s["link"].update(reference_pattern="(("), "link.reference_pattern: not a regular expression"),
    (lambda s: s["folders"].update(originals="Outra"), "folders: originals is one of the subfolders"),
    (lambda s: s["drafting"]["placeholders"].update(prazo="deadline.ghost"), "deadline.ghost is not a deadline kind"),
    (lambda s: s["indicators"]["deadlines"].update(ghost={"met_by": "sent"}), "indicators: deadline kind 'ghost'"),
])
def test_template_problems_settings_a_step_cannot_read_are_refused_with_rule_template(change, detail):
    found = template_store.problems(_with_yaml(_files(), "template.yaml", change), "oficios", "1")

    assert {p["rule"] for p in found} == {"template"} and any(detail in p["detail"] for p in found)


def test_template_problems_starter_files_of_a_new_template_have_none():
    assert template_store.problems(template_store._starter_files("novo", "Novo"), "novo", "1") == []


def test_template_readers_version_in_hand_keeps_what_was_read_to_itself():
    draft = templates.from_files(_with_yaml(_files(), "office.yaml", lambda o: o.update(columns=9)))

    assert templates.template_office(draft)["columns"] == 9
    assert templates.template_office("oficios")["columns"] != 9


# ── The repository's folders and their recorded versions (step 2, D-WB7) ───


def test_seed_templates_check_repository_folders_match_their_recorded_versions():
    assert seed_templates.check() == []


def test_seed_templates_check_changed_folder_without_new_version_fails(tmp_path, monkeypatch):
    digests = tmp_path / "digests.json"
    digests.write_text(json.dumps({"oficios": {"1": "0" * 64}}))
    monkeypatch.setattr(seed_templates, "folder_digests", lambda: {"oficios": {"1": "a" * 64}, "novo": {"1": "b" * 64}})

    assert seed_templates.check(digests) == [
        "oficios 1 changed after it was recorded: give the folder a new version",
        "novo 1 is not recorded: run scripts/seed_templates.py --record"]
    assert seed_templates.record(digests) == ["novo 1"]
    assert json.loads(digests.read_text())["oficios"]["1"] == "0" * 64  # a recorded version is never overwritten


# ── The platform's tables (steps 1 and 2) ───────────────────────────────────


@pg
def test_template_seed_publishes_each_folder_once(pg_engine):
    with sessionmaker(bind=pg_engine)() as db:
        template_store.seed(db)
        db.commit()
        again = template_store.seed(db)
        set_platform_context(db)
        stored = db.scalars(select(TemplateVersion).where(TemplateVersion.template_key == "oficios")).one()

    assert {r["outcome"] for r in again} == {"present"}
    assert (stored.status, stored.digest) == ("published", template_store.digest(_files()))


def _private_template(db, tenant_id: int) -> str:
    key = f"t_{uuid.uuid4().hex[:10]}"
    set_platform_context(db)
    db.add(StoredTemplate(key=key, name="Privado", visibility="private", for_tenant_id=tenant_id))
    db.flush()
    db.add(TemplateVersion(template_key=key, version="1", status="published", bundle={"files": {}}, layout={},
                           revision=1, digest="0" * 64))
    db.commit()
    return key


def _project(db, tenant_id: int, key: str) -> None:
    set_tenant_context(db, tenant_id)
    db.add(Project(tenant_id=tenant_id, project_key=f"p-{uuid.uuid4().hex[:8]}", name="P", template_key=key,
                   template_version="1", status="active"))
    db.commit()


@pg
def test_template_rls_tenant_reads_only_the_versions_its_projects_installed(pg_engine, make_member):
    tenant_a, _, _ = make_member(())
    tenant_b, _, _ = make_member(())
    with sessionmaker(bind=pg_engine)() as db:
        key = _private_template(db, tenant_a)
        _project(db, tenant_a, key)

        def visible(tenant_id):
            set_tenant_context(db, tenant_id)
            found = db.scalars(select(TemplateVersion.template_key).where(TemplateVersion.template_key == key)).all()
            db.rollback()
            return found

        assert (visible(tenant_a), visible(tenant_b)) == ([key], [])
        assert db.scalars(select(StoredTemplate.key).where(StoredTemplate.key == key)).all() == []  # no binding


@pg
def test_template_rls_tenant_session_cannot_write_templates(pg_engine, make_member):
    tenant_id, _, _ = make_member(())
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        with pytest.raises(DBAPIError):
            db.execute(text("INSERT INTO templates (key, name, visibility, created_at) VALUES ('x_y', 'X', 'public', now())"))


@pg
@pytest.mark.parametrize("statement", ["UPDATE template_versions SET notes = 'changed' WHERE template_key = :key",
                                       "DELETE FROM template_versions WHERE template_key = :key"])
def test_template_published_version_is_refused_by_the_database(pg_engine, make_member, statement):
    tenant_id, _, _ = make_member(())
    with sessionmaker(bind=pg_engine)() as db:
        key = _private_template(db, tenant_id)
        set_platform_context(db)
        with pytest.raises(DBAPIError, match="published"):
            db.execute(text(statement), {"key": key})


@pg
def test_template_bundle_function_reads_a_published_version_without_a_binding(pg_engine):
    with sessionmaker(bind=pg_engine)() as db:
        template_store.seed(db)
        db.commit()
        found = db.execute(text("SELECT template_bundle('oficios', '1')")).scalar()

    assert found["files"] == _files()


# ── The operators' API (step 4) ─────────────────────────────────────────────

ROUTES = [("get", "/api/v1/platform/templates"), ("post", "/api/v1/platform/templates"),
          ("get", "/api/v1/platform/templates/oficios"), ("post", "/api/v1/platform/templates/oficios/drafts"),
          ("post", "/api/v1/platform/templates/oficios/versions/1/publish"),
          ("put", "/api/v1/platform/templates/oficios/audience")]


@pg
@pytest.mark.parametrize("roles", [(), ("tenant_admin",)])
def test_templates_admin_does_not_exist_for_anyone_else(api_client, make_member, roles):
    _, _, headers = make_member(roles)
    for method, path in ROUTES:
        sent = {} if method == "get" else {"json": {}}
        assert getattr(api_client, method)(path, headers=headers, **sent).status_code == 404, path


@pg
def test_templates_admin_creates_publishes_and_drafts_with_platform_events(api_client, operator, pg_engine):
    tenant_id, operator_id, headers = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    base = "/api/v1/platform/templates"

    created = api_client.post(base, json={"key": key, "name": "Compras", "for_tenant_id": tenant_id}, headers=headers)
    again = api_client.post(base, json={"key": key, "name": "Compras", "for_tenant_id": tenant_id}, headers=headers)
    without_tenant = api_client.post(base, json={"key": f"{key}x", "name": "Compras"}, headers=headers)
    published = api_client.post(f"{base}/{key}/versions/1/publish", json={"notes": "Primeira versão."}, headers=headers)
    draft = api_client.post(f"{base}/{key}/drafts", json={"from_version": "1"}, headers=headers)
    second = api_client.post(f"{base}/{key}/drafts", json={"from_version": "1"}, headers=headers)
    shown = api_client.get(f"{base}/{key}", headers=headers).json()["data"]

    assert created.status_code == 201 and created.json()["data"]["visibility"] == "private"
    assert (again.status_code, without_tenant.status_code, second.status_code) == (409, 400, 409)
    assert published.json()["data"]["status"] == "published"
    assert draft.json()["data"] == draft.json()["data"] | {"version": "2", "status": "draft", "based_on": "1"}
    assert [(v["version"], v["status"]) for v in shown["versions"]] == [("1", "published"), ("2", "draft")]
    with sessionmaker(bind=pg_engine)() as db:
        actions = db.scalars(select(PlatformEvent.action).where(PlatformEvent.actor_user_id == operator_id)
                             .order_by(PlatformEvent.id)).all()
    assert actions == ["template.created", "template.published", "template.draft_started"]


@pg
def test_templates_admin_audience_public_clears_the_tenant(api_client, operator):
    tenant_id, _, headers = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    api_client.post("/api/v1/platform/templates", json={"key": key, "name": "X", "for_tenant_id": tenant_id},
                    headers=headers)

    made = api_client.put(f"/api/v1/platform/templates/{key}/audience", json={"visibility": "public"}, headers=headers)

    assert (made.json()["data"]["visibility"], made.json()["data"]["for_tenant_id"]) == ("public", None)
