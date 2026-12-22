"""The AI clients screen and the member's setup values (roadmap MR5 step 2), in the shape of Kirya Core's
`tenant/AiClientsPage.tsx` and `GET /oauth/chat-clients`.

One row per assistant: the platform's (Claude, ChatGPT) and the hosts an office issues its own client for (Gemini
Enterprise). Each with whether it is allowed, its tools (from the MCP registry, so a new tool appears with no screen
change), the people connected with it, and the values its setup asks for.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..mcp_adapter.tool_registry import SPECS
from ..models import OAuthClient
from . import ai_client_policy, mcp_tool_access, oauth_connections, oauth_office_clients
from .oauth_server import SCOPE

#: Where a person adds a connector in each web assistant.
OPEN_URLS = {"claude-ai": "https://claude.ai/settings/connectors", "chatgpt": "https://chatgpt.com/",
             "gemini-enterprise": "https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/"
                                   "set-up-custom-mcp-server"}


def endpoints(settings: Settings) -> dict[str, str]:
    base = settings.public_base_url.rstrip("/")
    return {"mcp_url": f"{base}/mcp/", "authorization_url": f"{base}/authorize", "token_url": f"{base}/token",
            "scopes": SCOPE}


def _office_client_ids(db: Session, tenant_id: int, host: str) -> list[str]:
    return list(db.scalars(select(OAuthClient.client_id).where(OAuthClient.tenant_id == tenant_id, OAuthClient.host == host)))


def assistant_clients(db: Session, tenant_id: int, key: str) -> list[str] | None:
    """The client ids an assistant key stands for in the office; None for an unknown key."""
    if key in oauth_office_clients.hosts():
        return _office_client_ids(db, tenant_id, key)
    if key in {client.client_id for client in ai_client_policy.platform_clients(db)}:
        return [key]
    return None


def _tools(off: set[str]) -> list[dict]:
    return [{"name": spec.name, "description": spec.description, "enabled": spec.name not in off}
            for spec in SPECS.values()]


def screen(db: Session, tenant_id: int, settings: Settings, now: datetime) -> dict:
    """What the office's administrator sees."""
    allowed = ai_client_policy.allowed_clients(db)
    switches = mcp_tool_access.switches(db)
    rows = [{"key": c.client_id, "name": c.client_name, "kind": "platform", "allowed": c.client_id in allowed,
             "client_ids": [c.client_id]} for c in ai_client_policy.platform_clients(db)]
    for host, profile in oauth_office_clients.hosts().items():
        issued = oauth_office_clients.office_clients(db, tenant_id)
        mine = [client for client in issued if client["host"] == host]
        rows.append({"key": host, "name": profile["client_name"], "kind": "office", "allowed": bool(mine),
                     "client_ids": _office_client_ids(db, tenant_id, host), "office_clients": mine})
    people = oauth_connections.people_of(db, [cid for row in rows for cid in row["client_ids"]], now)
    for row in rows:
        row["tools"] = _tools(switches.get(row["key"], set()))
        row["people"] = sorted({p["user_id"]: p for cid in row.pop("client_ids") for p in people[cid]}.values(),
                               key=lambda p: p["name"].lower())
        row["open_url"] = OPEN_URLS.get(row["key"])
    return {"policy": ai_client_policy.policy_of(db, tenant_id), "assistants": rows, "setup": endpoints(settings)}


def chat_clients(db: Session, tenant_id: int, settings: Settings) -> dict:
    """What a member needs to connect their own assistant: the allowed ones, with the MCP address and client ID."""
    if ai_client_policy.effective_mode(db, tenant_id) == "off":
        return {"clients": [], "mcp_url": endpoints(settings)["mcp_url"]}
    allowed = ai_client_policy.allowed_clients(db)
    clients = [{"client_id": c.client_id, "client_name": c.client_name, "kind": "platform",
                "open_url": OPEN_URLS.get(c.client_id)}
               for c in ai_client_policy.platform_clients(db) if c.client_id in allowed]
    for host, profile in oauth_office_clients.hosts().items():
        if any(c["host"] == host for c in oauth_office_clients.office_clients(db, tenant_id)):
            clients.append({"client_id": None, "client_name": profile["client_name"], "kind": "office",
                            "open_url": OPEN_URLS.get(host)})
    return {"clients": clients, "mcp_url": endpoints(settings)["mcp_url"]}
