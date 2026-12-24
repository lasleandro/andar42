"""The platform's registration of an AI assistant from the server (`scripts/register_ai_client.py`), which calls the
console's service (roadmap CA): its address and id rules are tested in `test_platform_ai_clients.py`."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.models import OAuthClient, PlatformEvent
from scripts.register_ai_client import register


@pytest.mark.postgres
def test_register_ai_client_adds_then_updates_the_client_keeping_its_uses(pg_engine):
    client_id = f"gemini-{uuid.uuid4().hex[:8]}"
    with sessionmaker(bind=pg_engine)() as db:
        register(db, client_id=client_id, name="Gemini", redirect_uris=["http://127.0.0.1:7777/cb"],
                 scopes=["andar42:read"])
        db.commit()
        register(db, client_id=client_id, name="Gemini CLI", redirect_uris=["https://gemini.example/cb"])
        db.commit()
        client = db.scalars(select(OAuthClient).where(OAuthClient.client_id == client_id)).one()
        actions = [e.action for e in db.scalars(select(PlatformEvent).order_by(PlatformEvent.id))
                   if (e.details or {}).get("client_id") == client_id]

    assert (client.client_name, client.redirect_uris, client.status, client.scopes) == (
        "Gemini CLI", ["https://gemini.example/cb"], "active", "andar42:read")
    assert actions == ["ai_client.registered", "ai_client.changed", "ai_client.redirects_changed"]
