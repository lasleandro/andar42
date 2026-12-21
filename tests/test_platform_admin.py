"""The development administrator from `.env` (local sign-in, development only). Real database."""

import uuid

import pytest

from backend.app.config import get_settings
from backend.app.services.platform_admin import DEV_TENANT_NAME

URL = "/api/v1/auth/local"
PASSWORD = "dev-password-123"


@pytest.fixture
def admin_email(auth_settings, monkeypatch):
    email = f"admin-{uuid.uuid4().hex[:8]}@andar42.test"
    monkeypatch.setenv("PLATFORM_ADMIN_EMAIL", email)
    monkeypatch.setenv("PLATFORM_ADMIN_PASSWORD", PASSWORD)
    get_settings.cache_clear()
    return email


@pytest.mark.postgres
def test_platform_admin_signs_in_as_administrator_of_the_development_office(api_client, admin_email):
    assert api_client.get(URL).json() == {"enabled": True}
    assert api_client.post(URL, json={"email": admin_email.upper(), "password": PASSWORD}).status_code == 204
    session = api_client.get("/api/v1/auth/session").json()
    assert session["user"]["email"] == admin_email and session["tenant"]["display_name"] == DEV_TENANT_NAME
    assert session["roles"] == ["tenant_admin"]


@pytest.mark.postgres
def test_platform_admin_signing_in_again_reuses_the_same_person_and_office(api_client, admin_email):
    api_client.post(URL, json={"email": admin_email, "password": PASSWORD})
    first = api_client.get("/api/v1/auth/session").json()
    api_client.cookies.clear()
    api_client.post(URL, json={"email": admin_email, "password": PASSWORD})
    again = api_client.get("/api/v1/auth/session").json()
    assert (again["user"]["id"], again["tenant"]["id"]) == (first["user"]["id"], first["tenant"]["id"])


@pytest.mark.postgres
def test_platform_admin_with_a_wrong_password_is_refused(api_client, admin_email):
    response = api_client.post(URL, json={"email": admin_email, "password": "wrong-password-1"})
    assert response.status_code == 401 and response.json()["detail"]["code"] == "INVALID_CREDENTIALS"
    assert "access_token" not in response.cookies


@pytest.mark.postgres
def test_platform_admin_not_configured_is_not_found(api_client, monkeypatch):
    monkeypatch.setenv("PLATFORM_ADMIN_PASSWORD", "")
    get_settings.cache_clear()
    assert api_client.get(URL).status_code == 404
    assert api_client.post(URL, json={"email": "a@b.test", "password": "whatever-123"}).status_code == 404
