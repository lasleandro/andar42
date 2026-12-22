"""The tools an office switches off for every assistant (roadmap MR5 step 2, D-MR6), copied and reduced from Kirya
Core's `services/tenant_mcp_tool_access.py`, and the catalogue its "Ferramentas MCP" screen lists.

Sparse and default-on: with no row an assistant lists every tool the person's roles allow. A row switches one tool off
for the whole office, so it leaves every assistant's list and answers as unknown. Assistants are not told apart: each
reads the same tools with the same person's access.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..mcp_adapter.tool_registry import FAMILIES
from ..models import TenantMcpToolOff
from ..services.role_catalog import ACCESS_ACTIONS
from .audit import record_event

_ACTIONS = {action.key: action for action in ACCESS_ACTIONS}


def tools_off(db: Session) -> frozenset[str]:
    """The tools the session's office switched off."""
    return frozenset(db.scalars(select(TenantMcpToolOff.tool_name)))


def catalogue(db: Session) -> list[dict[str, Any]]:
    """Every tool of the registry, by family in the registry's order: what it does, the action whose roles may call
    it, the roles themselves, whether it only reads, and whether the office has it on."""
    off = tools_off(db)
    return [{"name": spec.name, "family": family.__name__.rsplit(".", 1)[-1], "description": spec.description,
             "action": spec.action, "roles": sorted(_ACTIONS[spec.action].roles), "read_only": spec.read_only,
             "enabled": spec.name not in off}
            for family in FAMILIES for spec in family.TOOLS]


def set_tool(db: Session, principal: Principal, tool: str, enabled: bool) -> None:
    """Switch a tool on or off for every assistant of the office. The caller checked that it exists."""
    current = db.scalar(select(TenantMcpToolOff.id).where(TenantMcpToolOff.tool_name == tool))
    if enabled == (current is None):
        return
    if enabled:
        db.execute(delete(TenantMcpToolOff).where(TenantMcpToolOff.id == current))
    else:
        db.add(TenantMcpToolOff(tenant_id=principal.tenant_id, tool_name=tool, updated_by=principal.user_id))
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="mcp.tool_switched",
                 resource_type="mcp_tool", resource_id=tool, details={"enabled": enabled})
