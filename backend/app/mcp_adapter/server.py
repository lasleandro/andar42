"""The MCP server for the customer's AI assistant (roadmap FC6 step 4), reduced from Kirya Core's `mcp_adapter/`.

The tools are specs (`tool_spec.py`) listed in `tool_registry.py`; this server names none. It lists to a person the
tools their roles allow, each with the input schema of its model and hints derived from its spec, and runs every call
through `pipeline.py`; a tool the office switched off for the assistant is neither listed nor run. The SDK checks the
bearer token (`Andar42TokenVerifier`) before any of it. A tool the person
may not use answers as an unknown one does, and is recorded.

The OAuth routes (`/authorize`, `/token`, the metadata documents) are mounted at the API's root by `oauth_routes`.
"""

from __future__ import annotations

import json
from types import ModuleType
from typing import Any

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations
from pydantic import AnyHttpUrl

from ..config import Settings
from ..services.oauth_server import OAUTH_SCOPES, Sessions
from . import pipeline
from .oauth_provider import Andar42TokenVerifier, in_thread, mcp_resource
from .tool_registry import INSTRUCTIONS
from .tool_spec import ToolSpec


def owner() -> tuple[int, int, str]:
    token = get_access_token()
    if token is None or not token.claims:
        raise ToolError("Not authenticated")
    return token.claims["tenant_id"], token.claims["user_id"], token.client_id


def _annotations(spec: ToolSpec) -> ToolAnnotations:
    """Derived from the spec, so a hint cannot disagree with what the tool does. Gemini Enterprise asks the person to
    confirm every call not marked read-only."""
    return ToolAnnotations(readOnlyHint=spec.read_only, destructiveHint=spec.destructive, idempotentHint=spec.read_only,
                           openWorldHint=False)


def _tool(spec: ToolSpec) -> Tool:
    return Tool(name=spec.name, description=spec.description, input_schema=spec.model.model_json_schema(),
                annotations=_annotations(spec))


class Andar42MCPServer(MCPServer):
    """`way` is the module that lists and runs the tools (`listed`, `call`): the offices' `pipeline`, or the template
    builder's `builder_pipeline`."""

    def __init__(self, sessions: Sessions, way: ModuleType = pipeline, **kwargs: Any):
        super().__init__(**kwargs)
        self._sessions, self._way = sessions, way

    async def list_tools(self) -> list[Tool]:
        tenant_id, user_id, _ = owner()
        return [_tool(spec) for spec in await in_thread(self._way.listed, self._sessions, tenant_id, user_id)]

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Context | None = None) -> CallToolResult:
        tenant_id, user_id, client_id = owner()
        outcome = await in_thread(self._way.call, self._sessions, tenant_id, user_id, client_id, name, arguments)
        if outcome is None:
            return CallToolResult(content=[TextContent(type="text", text=f"Unknown tool: {name[:100]}")], is_error=True)
        text = json.dumps(outcome.payload, ensure_ascii=False, default=str)
        return CallToolResult(content=[TextContent(type="text", text=text)], is_error=outcome.error)


def build_server(settings: Settings, sessions: Sessions) -> Andar42MCPServer:
    resource = mcp_resource(settings)
    return Andar42MCPServer(
        sessions, name="Andar 42", instructions=INSTRUCTIONS, token_verifier=Andar42TokenVerifier(sessions),
        auth=AuthSettings(issuer_url=AnyHttpUrl(settings.public_base_url), resource_server_url=AnyHttpUrl(resource),
                          required_scopes=list(OAUTH_SCOPES), validate_token_resource=False))
