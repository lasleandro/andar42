"""The template builder's MCP server (roadmap BM1, D-BM1, D-BM2), mounted at `/mcp-build/` beside the offices' one.

A second server, not a family of tools on `/mcp/`: it acts for a platform operator, it writes template drafts and it
reads no office's data, so its tools, pipeline and scope stay apart. It accepts only tokens of the builder's scope
(`andar42:build`), of an assistant on the team's own list; the offices' server requires `andar42:read`, so neither
token opens the other server. The language guide is also a resource, read under the same operator check as a tool.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ResourceNotFoundError
from mcp.types import Resource
from pydantic import AnyHttpUrl, AnyUrl

from ..config import Settings
from ..services.oauth_server import BUILD_SCOPE, Sessions
from . import builder_guide, builder_pipeline
from .builder_tools import INSTRUCTIONS
from .oauth_provider import Andar42TokenVerifier, builder_resource, in_thread
from .server import Andar42MCPServer, owner


class BuilderMCPServer(Andar42MCPServer):
    async def _operator(self) -> bool:
        tenant_id, user_id, _ = owner()
        return await in_thread(builder_pipeline.may_read, self._sessions, tenant_id, user_id)

    async def list_resources(self) -> list[Resource]:
        return await super().list_resources() if await self._operator() else []

    async def read_resource(self, uri: AnyUrl | str, context: Context | None = None) -> Iterable[Any]:
        if not await self._operator():
            raise ResourceNotFoundError("Unknown resource")
        return await super().read_resource(uri, context)


def build_builder_server(settings: Settings, sessions: Sessions) -> BuilderMCPServer:
    resource = builder_resource(settings)
    if resource is None:
        raise RuntimeError("the template builder needs MCP_ENABLED and MCP_BUILDER_ENABLED")
    server = BuilderMCPServer(
        sessions, builder_pipeline, name="Andar 42 template builder", instructions=INSTRUCTIONS,
        token_verifier=Andar42TokenVerifier(sessions),
        auth=AuthSettings(issuer_url=AnyHttpUrl(settings.public_base_url), resource_server_url=AnyHttpUrl(resource),
                          required_scopes=[BUILD_SCOPE], validate_token_resource=False))
    server.resource(builder_guide.GUIDE_URI, name="guide", title="The template language guide",
                    mime_type="text/markdown")(_guide)
    return server


def _guide() -> str:
    return builder_guide.overview()
