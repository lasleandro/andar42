"""Andar 42 API: application factory, security headers, error containment and health probes."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from . import error_codes
from .api import alerts, audit, auth, cases, connections, flows, health, hooks, indicators, installations, invitations, me, members, messages, model_credential, oauth, office, platform, projects, roles, tasks, team_profile, templates_admin, words
from .config import Settings, get_settings
from .core.access import public
from .error_responses import error_body
from .log_redaction import redact_path, redact_target
from .observability import setup_tracing
from .services import templates
from .services.request_context import resolve_client_address, set_request_origin
from .spa_static import SpaStaticFiles

logger = logging.getLogger(__name__)

HEALTH_PATHS = frozenset({"/health/live", "/health/ready"})

#: The app shell loads only its own bundle. Vite emits no inline script, so none is allowed.
APP_SHELL_CSP = "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
#: Every other answer is data: nothing in it may load or be framed.
DATA_CSP = "default-src 'none'; frame-ancestors 'none'"


class HealthCheckAccessFilter(logging.Filter):
    """Drop health-probe access lines: the platform pings them every few seconds."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3 and isinstance(args[2], str):
            return args[2].split("?", 1)[0] not in HEALTH_PATHS
        return True


class CredentialRedactionFilter(logging.Filter):
    """Keep invitation paths, sign-in callback queries and token query parameters out of the access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3 and isinstance(args[2], str):
            target = redact_target(args[2])
            if target != args[2]:
                record.args = (*args[:2], target, *args[3:])
        return True


logging.getLogger("uvicorn.access").addFilter(HealthCheckAccessFilter())
logging.getLogger("uvicorn.access").addFilter(CredentialRedactionFilter())


def _sessions() -> Session:
    from .core.database import get_session_factory

    return get_session_factory()()


def create_app(settings: Settings | None = None, sessions: Callable[[], Session] | None = None) -> FastAPI:
    """Build the API. Tests pass their own settings (and the sessions the MCP server opens); the server uses the ones
    of the environment."""
    settings = settings or get_settings()
    templates.configure(sessions or _sessions)  # template versions built in the editor (roadmap WB0)
    development = settings.environment.strip().lower() == "development"
    mcp_app = builder_app = None
    if settings.mcp_enabled:
        from urllib.parse import urlsplit

        from mcp.server.transport_security import TransportSecuritySettings

        from .core.database import get_session_factory
        from .mcp_adapter.server import build_server

        sessions = sessions or get_session_factory()
        mcp_server = build_server(settings, sessions)
        # DNS-rebinding protection: only the API's public host may be named in the Host header.
        public_url = urlsplit(settings.public_base_url)
        security = TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=[public_url.netloc],
                                             allowed_origins=[f"{public_url.scheme}://{public_url.netloc}"])
        mcp_app = mcp_server.streamable_http_app(stateless_http=True, json_response=True, streamable_http_path="/",
                                                 transport_security=security)
        if settings.mcp_builder_enabled:  # the template builder for the team's assistants (roadmap BM1)
            from .mcp_adapter.builder_server import build_builder_server

            builder_server = build_builder_server(settings, sessions)
            builder_app = builder_server.streamable_http_app(stateless_http=True, json_response=True,
                                                             streamable_http_path="/", transport_security=security)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if mcp_app is None:
            yield
            return
        async with mcp_server.session_manager.run():
            if builder_app is None:
                yield
                return
            async with builder_server.session_manager.run():
                yield

    # The interactive documentation lists every route; it is served in development only.
    app = FastAPI(title="Andar 42", docs_url="/docs" if development else None, redoc_url=None,
                  openapi_url="/openapi.json" if development else None, lifespan=lifespan)
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
    )
    setup_tracing(app, settings)  # no-op unless OTEL_ENABLED=true and an endpoint is configured

    @app.middleware("http")
    async def contain_errors_and_set_security_headers(request: Request, call_next):
        # Who is calling, from where: read by the audit trail for every event this request writes.
        set_request_origin(resolve_client_address(request.client.host if request.client else None,
                                                  request.headers.get("x-forwarded-for")),
                           request.headers.get("user-agent"))
        try:
            response = await call_next(request)
        except Exception:
            # Answered here, not by the server's own 500 handler: the client gets a generic message with the
            # security headers, and the detail goes to the server log only.
            logger.exception("Unhandled error on %s %s", request.method, redact_path(request.url.path))
            response = JSONResponse(status_code=500, content=error_body(error_codes.INTERNAL_ERROR, "Internal server error"))
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if settings.hsts_enabled:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        html = response.headers.get("content-type", "").startswith("text/html")
        response.headers.setdefault("Content-Security-Policy", APP_SHELL_CSP if html else DATA_CSP)
        return response

    @app.get("/health/live", dependencies=[Depends(public)])
    async def health_live() -> dict:
        """Liveness: the process serves requests. Public by design; no dependency is consulted."""
        return {"status": "alive"}

    @app.get("/health/ready", dependencies=[Depends(public)])
    def health_ready():
        """Readiness: the database answers and the schema is at this build's revision. Public by design;
        the answer carries a fixed reason code and nothing else."""
        from .core.database import get_engine
        from .services.readiness import readiness_failure

        reason = readiness_failure(get_engine())
        if reason is not None:
            return JSONResponse(status_code=503, content={"status": "unavailable", "reason": reason})
        return {"status": "ready"}

    app.include_router(auth.router)
    app.include_router(audit.router)
    app.include_router(invitations.router)
    app.include_router(members.router)
    app.include_router(projects.router)
    app.include_router(tasks.router)
    app.include_router(cases.router)
    app.include_router(flows.router)
    app.include_router(connections.router)
    app.include_router(model_credential.router)
    app.include_router(hooks.router)
    app.include_router(alerts.router)
    app.include_router(office.router)
    app.include_router(indicators.router)
    app.include_router(messages.router)
    app.include_router(me.router)
    app.include_router(platform.router)
    app.include_router(templates_admin.router)
    app.include_router(templates_admin.sandbox_router)
    app.include_router(installations.router)
    app.include_router(words.router)
    app.include_router(health.router)
    app.include_router(oauth.router)
    app.include_router(roles.router)
    app.include_router(team_profile.router)
    if mcp_app is not None:
        from .mcp_adapter.oauth_routes import build_oauth_routes

        app.router.routes.extend(build_oauth_routes(settings, sessions))
        app.mount("/mcp", mcp_app)
        if builder_app is not None:
            from .mcp_adapter.oauth_provider import BUILDER_PATH

            app.mount(BUILDER_PATH, builder_app)

    bundle = settings.frontend_bundle
    if bundle is not None:
        # Last, so every API route above takes precedence over the client-route fallback.
        app.mount("/", SpaStaticFiles(directory=str(bundle)), name="frontend")
    return app


app = create_app()
