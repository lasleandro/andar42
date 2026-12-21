"""The API skeleton: health probes, security headers, error containment and settings (roadmap FC0 step 5)."""

import logging

import pytest
from fastapi.testclient import TestClient

from backend.app import main
from backend.app.config import Settings
from backend.app.services import readiness


def make_settings(**overrides) -> Settings:
    # No frontend bundle: these tests are about the API alone, whether or not frontend/dist has been built.
    values = {"pg_local_user": "u", "pg_local_password": "p", "environment": "development",
              "frontend_dist": "/nonexistent-andar42-bundle", "jwt_secret_key": "s" * 48, "encryption_key": "A" * 43,
              "cookie_secure": True, "secret_store_provider": "azure_key_vault", "azure_key_vault_uri": "https://vault.test/",
              **overrides}
    return Settings(_env_file=None, **values)


@pytest.fixture
def client():
    app = main.create_app(make_settings())

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret detail token=abc")

    return TestClient(app, raise_server_exceptions=False)


def test_health_live_answers_without_dependencies(client):
    response = client.get("/health/live")
    assert response.status_code == 200 and response.json() == {"status": "alive"}


@pytest.mark.parametrize("reason, status_code, body", [
    (None, 200, {"status": "ready"}),
    (readiness.DATABASE_UNAVAILABLE, 503, {"status": "unavailable", "reason": "database_unavailable"}),
])
def test_health_ready_reports_fixed_codes(client, monkeypatch, reason, status_code, body):
    monkeypatch.setattr(readiness, "readiness_failure", lambda engine: reason)
    monkeypatch.setattr("backend.app.core.database.get_engine", lambda: None)
    response = client.get("/health/ready")
    assert response.status_code == status_code and response.json() == body


def test_security_headers_on_every_response(client):
    headers = client.get("/health/live").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["content-security-policy"] == main.DATA_CSP
    assert "strict-transport-security" not in headers


def test_hsts_header_follows_the_setting():
    client = TestClient(main.create_app(make_settings(hsts_enabled=True)))
    assert "max-age" in client.get("/health/live").headers["strict-transport-security"]


def test_unhandled_error_returns_generic_body_and_logs_detail(client, caplog):
    with caplog.at_level(logging.ERROR, logger="backend.app.main"):
        response = client.get("/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": {"code": "INTERNAL_ERROR", "message": "Internal server error"}}
    assert "secret detail" not in response.text
    assert response.headers["x-frame-options"] == "DENY"
    assert "secret detail" in caplog.text


def test_docs_served_only_in_development():
    assert TestClient(main.create_app(make_settings())).get("/openapi.json").status_code == 200
    production = main.create_app(make_settings(environment="production", pg_sslmode="verify-full"))
    assert TestClient(production).get("/openapi.json").status_code == 404


def test_access_log_redacts_token_and_drops_health_probes():
    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s"', ("1.2.3.4", "GET", "/x?token=abc&a=1"), None)
    assert main.CredentialRedactionFilter().filter(record) and record.args[2] == "/x?token=[redacted]&a=1"
    probe = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s"', ("1.2.3.4", "GET", "/health/ready"), None)
    assert main.HealthCheckAccessFilter().filter(probe) is False


@pytest.mark.parametrize("environment, configured, expected", [
    ("development", "", "prefer"),
    ("production", "", "verify-full"),
    ("development", "disable", "disable"),
    ("staging", "require", "require"),
])
def test_settings_sslmode_defaults_by_environment(environment, configured, expected):
    assert make_settings(environment=environment, pg_sslmode=configured).pg_sslmode == expected


def test_settings_weak_sslmode_outside_development_is_refused():
    with pytest.raises(ValueError, match="sslmode"):  # pydantic wraps the policy's SslmodeRefused
        make_settings(environment="production", pg_sslmode="prefer")


@pytest.mark.parametrize("override, refusal", [
    ({"jwt_secret_key": "s" * 31}, "JWT_SECRET_KEY must be at least 32 bytes"),
    ({"jwt_previous_secret_key": "p" * 31}, "JWT_PREVIOUS_SECRET_KEY must be at least 32 bytes"),
    ({"jwt_secret_key": "@Microsoft.KeyVault(VaultName=v;SecretName=jwt-secret-key)"}, "unresolved Key Vault reference"),
    ({"encryption_key": ""}, "ENCRYPTION_KEY must be the base64url of 32 bytes"),
    ({"encryption_key": "A" * 22}, "ENCRYPTION_KEY must be the base64url of 32 bytes"),
    ({"cookie_secure": False}, "COOKIE_SECURE must be true"),
    ({"secret_store_provider": "local_encrypted"}, "SECRET_STORE_PROVIDER must be azure_key_vault"),
    ({"platform_admin_email": "a@b.test", "platform_admin_password": "p" * 16}, "PLATFORM_ADMIN_PASSWORD is for development only"),
], ids=["short-secret", "short-previous-secret", "unresolved-reference", "no-key", "short-key", "plain-http-cookies",
        "local-secret-store", "development-admin"])
def test_settings_outside_development_refuse_weak_session_settings(override, refusal):
    with pytest.raises(ValueError, match=refusal):
        make_settings(environment="production", **override)


def test_settings_development_admin_needs_an_address_and_a_long_password():
    with pytest.raises(ValueError, match="at least 12 characters"):
        make_settings(platform_admin_email="a@b.test", platform_admin_password="short")


def test_settings_database_url_never_shows_the_password():
    url = make_settings(pg_local_password="s3cret-value").database_url()
    assert "s3cret-value" not in str(url) and url.drivername == "postgresql+psycopg"
