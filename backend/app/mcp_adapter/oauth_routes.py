"""The OAuth server's HTTP surface, at the API's root (ported, reduced, from Kirya Core's `oauth_routes.py`).

OAuth 2.1 and RFC 8414/9728 fix these paths (`/authorize`, `/token`, `/.well-known/...`), so they cannot live under
`/api`. The SDK builds the routes; this module adds the provider and a per-address rate limit on each, since they are
reachable without a session, and on `/token` the check of an office's own client's secret (`token_guard`). No registration endpoint (clients are pre-registered) and no revocation endpoint (the SDK's
needs a client secret; a tenant admin revokes by no longer allowing the client).
"""

from __future__ import annotations

from fastapi import HTTPException
from mcp.server.auth.routes import create_auth_routes, create_protected_resource_routes
from pydantic import AnyHttpUrl
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from ..config import Settings
from ..services.oauth_server import BUILD_SCOPE, OAUTH_SCOPES, Sessions
from ..services.rate_limit import check_rate_limit
from ..services.request_context import resolve_client_address
from .oauth_provider import Andar42OAuthProvider, builder_resource, mcp_resource
from .token_guard import TokenGuard

REQUESTS_PER_MINUTE = 60
_BUCKETS: dict = {}


class _RateLimited:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        client = scope.get("client")
        headers = {key.decode("latin-1"): value.decode("latin-1") for key, value in scope.get("headers", [])}
        address = resolve_client_address(client[0] if client else None, headers.get("x-forwarded-for")) or "unknown"
        try:
            check_rate_limit(_BUCKETS, address, max_requests=REQUESTS_PER_MINUTE, window_seconds=60)
        except HTTPException:
            response = JSONResponse({"error": "temporarily_unavailable", "error_description": "Too many requests"},
                                    status_code=429)
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


def build_oauth_routes(settings: Settings, sessions: Sessions) -> list[Route]:
    issuer = AnyHttpUrl(settings.public_base_url)
    routes = create_auth_routes(Andar42OAuthProvider(settings, sessions), issuer)
    # Both forms of the address are the same resource: a client that drops the trailing slash looks the metadata up
    # at the bare path (RFC 9728 §3.3).
    served = [(mcp_resource(settings), list(OAUTH_SCOPES), "Andar 42")]
    if builder_resource(settings) is not None:  # the template builder (roadmap BM1): its own scope
        served.append((builder_resource(settings), [BUILD_SCOPE], "Andar 42 template builder"))
    for resource, scopes, name in served:
        for address in (resource, resource.rstrip("/")):
            routes += create_protected_resource_routes(AnyHttpUrl(address), [issuer], scopes_supported=scopes,
                                                       resource_name=name)
    return [Route(route.path, methods=sorted(route.methods or []),
                  endpoint=_RateLimited(TokenGuard(route.app, sessions) if route.path == "/token" else route.app))
            for route in routes]
