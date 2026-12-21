"""The platform's registration of an AI assistant (`scripts/register_ai_client.py`)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.models import OAuthClient
from scripts.register_ai_client import register


@pytest.mark.parametrize("client_id, uris", [
    ("gemini-cli", ["http://example.com/callback"]),     # plain http off the loopback
    ("gemini-cli", ["https://example.com/cb#fragment"]),
    ("gemini-cli", []),
    ("x", ["https://example.com/cb"]),                   # id too short
])
def test_register_ai_client_refuses_an_unsafe_return_address_or_a_bad_id(client_id, uris):
    with pytest.raises(ValueError):
        register(None, client_id=client_id, name="Gemini", redirect_uris=uris)


@pytest.mark.postgres
def test_register_ai_client_adds_then_updates_the_client(pg_engine):
    client_id = f"gemini-{uuid.uuid4().hex[:8]}"
    with sessionmaker(bind=pg_engine)() as db:
        register(db, client_id=client_id, name="Gemini", redirect_uris=["http://127.0.0.1:7777/cb"])
        db.commit()
        register(db, client_id=client_id, name="Gemini CLI", redirect_uris=["https://gemini.example/cb"])
        db.commit()
        client = db.scalars(select(OAuthClient).where(OAuthClient.client_id == client_id)).one()
    assert (client.client_name, client.redirect_uris, client.status) == ("Gemini CLI", ["https://gemini.example/cb"], "active")
