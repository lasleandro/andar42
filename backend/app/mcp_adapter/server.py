"""The MCP server for the customer's AI assistant (roadmap FC6 step 4), reduced from Kirya Core's `mcp_adapter/`.

Four read-only tools (`services/assistant.py`). The SDK checks the bearer token (`Andar42TokenVerifier`) before any
call; each tool then finds the person and the tenant from that token, never from its arguments, answers with the web's
access rules, and records the call in the trail with the client that made it. A call to any other tool name (an
attempt to approve, say) is refused the way an unknown tool is, and recorded too.

The OAuth routes (`/authorize`, `/token`, the metadata documents) are mounted at the API's root by `oauth_routes`.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl

from ..config import Settings
from ..core.database import tenant_transaction
from ..services import assistant
from ..services.audit import record_event
from ..services.oauth_server import OAUTH_SCOPES, Sessions
from .oauth_provider import Andar42TokenVerifier, in_thread, mcp_resource

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
INSTRUCTIONS = ("Andar 42 runs the office's workflows. These tools read the signed-in person's work: their tasks, the "
                "flows of their projects, and where a run is and how it got there. Nothing can be decided or approved "
                "here; the person does that in the Andar 42 panel.")


def _owner() -> tuple[int, int, str]:
    token = get_access_token()
    if token is None or not token.claims:
        raise ToolError("Not authenticated")
    return token.claims["tenant_id"], token.claims["user_id"], token.client_id


def _record(db, tenant_id: int, user_id: int, client_id: str, action: str, tool: str, details: dict) -> None:
    record_event(db, tenant_id=tenant_id, actor_user_id=user_id, action=action, resource_type="mcp_tool",
                 resource_id=tool, details=details, client_id=client_id)


class Andar42MCPServer(MCPServer):
    """Refuses, and records, a call to a tool it does not have."""

    def __init__(self, sessions: Sessions, **kwargs: Any):
        super().__init__(**kwargs)
        self._sessions = sessions

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Context | None = None):
        if name not in assistant.TOOLS:
            tenant_id, user_id, client_id = _owner()

            def refuse() -> None:
                with tenant_transaction(self._sessions, tenant_id) as db:
                    _record(db, tenant_id, user_id, client_id, "mcp.tool_refused", name[:100], {})

            await in_thread(refuse)
        return await super().call_tool(name, arguments, context)


def build_server(settings: Settings, sessions: Sessions) -> Andar42MCPServer:
    resource = mcp_resource(settings)
    server = Andar42MCPServer(
        sessions, name="Andar 42", instructions=INSTRUCTIONS, token_verifier=Andar42TokenVerifier(sessions),
        auth=AuthSettings(issuer_url=AnyHttpUrl(settings.public_base_url), resource_server_url=AnyHttpUrl(resource),
                          required_scopes=list(OAUTH_SCOPES), validate_token_resource=False))

    async def run(tool: str, answer: Callable[..., Any], details: dict[str, Any], *args: Any) -> str:
        tenant_id, user_id, client_id = _owner()

        def call() -> Any:
            with tenant_transaction(sessions, tenant_id) as db:
                principal = assistant.principal_of(db, user_id, tenant_id)
                if principal is None:
                    return None, False
                result = answer(db, principal, *args)
                _record(db, tenant_id, user_id, client_id, "mcp.tool_called", tool, details | {"found": result is not None})
                return result, True

        result, allowed = await in_thread(call)
        if not allowed:
            raise ToolError("Not authorized")
        if result is None:
            raise ToolError("Run not found")
        return json.dumps(result, ensure_ascii=False)

    @server.tool(annotations=READ_ONLY)
    async def list_workflows() -> str:
        """The flows published in the projects you can open, at their latest version."""
        return await run("list_workflows", assistant.list_workflows, {})

    @server.tool(annotations=READ_ONLY)
    async def list_my_tasks() -> str:
        """Your open tasks, the riskiest first: title, case, due time and risk."""
        return await run("list_my_tasks", lambda db, p: assistant.list_my_tasks(db, p, datetime.now(timezone.utc)), {})

    @server.tool(annotations=READ_ONLY)
    async def get_run_status(run_id: int) -> str:
        """Where a run is now: its state, its current step and the tasks it waits for."""
        return await run("get_run_status", assistant.get_run_status, {"run_id": run_id}, run_id)

    @server.tool(annotations=READ_ONLY)
    async def explain_execution(run_id: int) -> str:
        """Each step a run went through, with the decision taken at each task and the outcome of each action."""
        return await run("explain_execution", assistant.explain_execution, {"run_id": run_id}, run_id)

    return server
