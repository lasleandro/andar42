"""The tools an office switches off for one assistant (roadmap MR5 step 2, D-MR6), copied and reduced from Kirya Core's
`services/tenant_mcp_tool_access.py`.

Sparse and default-on: with no row an assistant lists every tool the person's roles allow. A row switches one tool off
for one assistant, so it leaves that assistant's list and answers as unknown. A switch is kept by the assistant's key:
a platform client's id, or for an office's own client the host it was issued from (`gemini-enterprise`), so a tool
switched off for Gemini stays off after the office issues a new client.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..models import OAuthClient, TenantMcpToolOff
from .audit import record_event


def assistant_key(db: Session, client_id: str) -> str:
    """The key a client's switches are kept under: its host for an office's own client, else its id."""
    return db.scalar(select(OAuthClient.host).where(OAuthClient.client_id == client_id)) or client_id


def tools_off(db: Session, client_id: str) -> frozenset[str]:
    """The tools the session's office switched off for this client."""
    key = assistant_key(db, client_id)
    return frozenset(db.scalars(select(TenantMcpToolOff.tool_name).where(TenantMcpToolOff.client_id == key)))


def switches(db: Session) -> dict[str, set[str]]:
    """Every switch of the session's office, by assistant key."""
    found: dict[str, set[str]] = {}
    for key, tool in db.execute(select(TenantMcpToolOff.client_id, TenantMcpToolOff.tool_name)):
        found.setdefault(key, set()).add(tool)
    return found


def set_tool(db: Session, principal: Principal, key: str, tool: str, enabled: bool) -> None:
    """Switch a tool on or off for one assistant. The caller checked that both exist."""
    current = db.scalar(select(TenantMcpToolOff.id).where(TenantMcpToolOff.client_id == key,
                                                          TenantMcpToolOff.tool_name == tool))
    if enabled == (current is None):
        return
    if enabled:
        db.execute(delete(TenantMcpToolOff).where(TenantMcpToolOff.id == current))
    else:
        db.add(TenantMcpToolOff(tenant_id=principal.tenant_id, client_id=key, tool_name=tool,
                                updated_by=principal.user_id))
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="mcp.tool_switched",
                 resource_type="mcp_tool", resource_id=tool, details={"assistant": key, "enabled": enabled})
