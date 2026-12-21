"""Every API route declares who may call it: no route is open by omission (roadmap FC2 step 4)."""

import functools

from fastapi.routing import APIRoute, iter_route_contexts

from backend.app import main
from backend.app.config import Settings
from backend.app.core.access import get_principal, public


@functools.cache
def _routes() -> tuple[APIRoute, ...]:
    app = main.create_app(Settings(_env_file=None, pg_local_user="u", pg_local_password="p",
                                   frontend_dist="/nonexistent-andar42-bundle"))
    return tuple(context.route for context in iter_route_contexts(app.routes) if isinstance(context.route, APIRoute))


def _calls(dependant) -> set:
    found = {dependant.call}
    for child in dependant.dependencies:
        found |= _calls(child)
    return found


def test_route_guards_every_api_route_declares_a_guard():
    unguarded = [f"{sorted(route.methods)} {route.path}" for route in _routes()
                 if not _calls(route.dependant) & {get_principal, public}]
    assert not unguarded, "routes without a guard (require_access, get_principal or public):\n" + "\n".join(unguarded)


def test_route_guards_public_routes_are_the_known_few():
    public_paths = {route.path for route in _routes() if public in _calls(route.dependant)}
    assert public_paths == {"/health/live", "/health/ready", "/api/v1/auth/google/start", "/api/v1/auth/google/callback",
                            "/api/v1/auth/refresh", "/api/v1/auth/local"}
