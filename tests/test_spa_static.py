"""Behavior tests for the single-page-application static handler (ported from Kirya Core)."""

import pytest
from starlette.applications import Starlette
from starlette.routing import Mount, Route
from starlette.responses import JSONResponse
from starlette.testclient import TestClient

from backend.app import main
from backend.app.config import Settings
from backend.app.spa_static import SpaStaticFiles


@pytest.fixture()
def client(tmp_path):
    (tmp_path / "index.html").write_text("<html>shell</html>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app-abc123.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    app = Starlette(routes=[
        Route("/api/ping", lambda request: JSONResponse({"ok": True})),
        Mount("/", SpaStaticFiles(directory=str(tmp_path))),
    ])
    return TestClient(app)


def test_spa_static_root_returns_app_shell_without_cache(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.text == "<html>shell</html>"
    assert response.headers["cache-control"] == "no-cache"


def test_spa_static_client_route_returns_app_shell(client):
    response = client.get("/casos/42")

    assert response.status_code == 200
    assert response.text == "<html>shell</html>"


def test_spa_static_bundle_file_served(client):
    assert client.get("/assets/app-abc123.js").text == "console.log(1)"
    assert client.get("/favicon.svg").text == "<svg/>"


def test_spa_static_missing_asset_returns_404(client):
    assert client.get("/assets/app-old999.js").status_code == 404


def test_spa_static_unknown_api_path_returns_404(client):
    assert client.get("/api/ping").json() == {"ok": True}
    assert client.get("/api/does-not-exist").status_code == 404
    assert client.get("/mcp/anything").status_code == 404


def test_spa_static_path_traversal_not_served(client, tmp_path):
    (tmp_path.parent / "secret.txt").write_text("secret")

    response = client.get("/../secret.txt")

    assert "secret" not in response.text


def test_spa_static_login_route_returns_app_shell(client):
    response = client.get("/login")

    assert response.status_code == 200
    assert response.text == "<html>shell</html>"


def _settings(**overrides):
    return Settings(_env_file=None, pg_local_user="u", pg_local_password="p", **overrides)


def test_frontend_bundle_missing_leaves_api_only(tmp_path):
    assert _settings(frontend_dist=str(tmp_path / "missing")).frontend_bundle is None
    app = main.create_app(_settings(frontend_dist=str(tmp_path / "missing")))
    assert TestClient(app).get("/").status_code == 404


def test_frontend_bundle_served_by_the_api_after_its_routes(tmp_path):
    (tmp_path / "index.html").write_text("<html>shell</html>")
    client = TestClient(main.create_app(_settings(frontend_dist=str(tmp_path))))
    shell = client.get("/casos/7")
    assert shell.text == "<html>shell</html>" and shell.headers["content-security-policy"] == main.APP_SHELL_CSP
    assert client.get("/health/live").json() == {"status": "alive"}
    assert client.get("/health/unknown").status_code == 404
