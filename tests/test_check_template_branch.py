"""The rule of the template proof (ON7 step 2): a branch adding a template changes no platform code."""
import pytest

from scripts import check_template_branch as rule


def test_check_template_branch_new_template_with_platform_change_fails(monkeypatch, capsys):
    monkeypatch.setattr(rule, "branch_changes", lambda base: [
        ("A", "templates/contas_a_pagar/template.yaml"), ("A", "templates/contas_a_pagar/flows/a.yaml"),
        ("M", "backend/app/services/objects.py"), ("D", "frontend/src/panel/Old.tsx"), ("M", "docs/x.md")])

    assert rule.main(["origin/main"]) == 1
    err = capsys.readouterr().err
    assert "contas_a_pagar" in err
    assert "backend/app/services/objects.py" in err and "frontend/src/panel/Old.tsx" in err
    assert "docs/x.md" not in err


@pytest.mark.parametrize("changes", [
    [("A", "templates/contas_a_pagar/template.yaml"), ("A", "tests/test_x.py"), ("M", "docs/x.md"),
     ("M", "backend/tests/helper.py")],
    [("M", "templates/juridico_oficios/template.yaml"), ("M", "backend/app/flows/catalog.py")],
    [("A", "templates/juridico_oficios/flows/template.yaml"), ("M", "frontend/src/main.tsx")],
])
def test_check_template_branch_without_new_template_or_platform_change_passes(monkeypatch, changes):
    monkeypatch.setattr(rule, "branch_changes", lambda base: changes)

    assert rule.main(["origin/main"]) == 0


def test_check_template_branch_rename_counts_both_paths(monkeypatch):
    monkeypatch.setattr(rule.subprocess, "run", lambda *a, **k: type("Done", (), {
        "stdout": "R100\tbackend/app/a.py\tdocs/a.py\nA\ttemplates/new/template.yaml\n"})())

    assert rule.branch_changes("origin/main") == [
        ("R", "backend/app/a.py"), ("R", "docs/a.py"), ("A", "templates/new/template.yaml")]


def test_check_template_branch_without_base_is_a_usage_error():
    assert rule.main([]) == 2
