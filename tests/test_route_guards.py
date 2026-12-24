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
                            "/api/v1/auth/refresh", "/api/v1/auth/local",
                            # Workspace pushes: no session, the origin is checked instead (FC4 step 2)
                            "/api/v1/hooks/gmail", "/api/v1/hooks/drive"}


def _admitted(route: APIRoute) -> frozenset[str]:
    """The roles the route's `require_access` guards admit (the `wanted` each guard closes over)."""
    roles: set[str] = set()
    for call in _calls(route.dependant):
        roles |= next((cell.cell_contents for cell in getattr(call, "__closure__", None) or ()
                       if isinstance(cell.cell_contents, frozenset)), frozenset())
    return frozenset(roles)


def test_route_guards_settings_admin_reaches_the_settings_routes_only():
    """The gestor de configuração sets the office up and sees none of its work (FC6b step 0). A route opened to it is
    a decision made here, in this list; routes on `get_principal` filter by grants, which it has none of."""
    opened = {(method, route.path) for route in _routes() if "settings_admin" in _admitted(route) for method in route.methods}
    assert opened == {
        ("GET", "/api/v1/audit/events"),  # the setup events only
        ("POST", "/api/v1/invitations"), ("GET", "/api/v1/invitations"), ("DELETE", "/api/v1/invitations/{invitation_id}"),
        ("GET", "/api/v1/members"), ("PATCH", "/api/v1/members/{membership_id}"),
        ("POST", "/api/v1/members/{membership_id}/grants"), ("DELETE", "/api/v1/access-grants/{grant_id}"),
        ("GET", "/api/v1/projects"), ("POST", "/api/v1/projects"),
        ("POST", "/api/v1/projects/{project_id}/carteiras"),
        ("GET", "/api/v1/projects/{project_id}/desks"), ("GET", "/api/v1/projects/{project_id}/labels"), ("PUT", "/api/v1/projects/{project_id}/labels"),
        ("GET", "/api/v1/projects/{project_id}/policy-parameters"),
        ("PUT", "/api/v1/projects/{project_id}/policy-parameters"),
        ("GET", "/api/v1/projects/{project_id}/automation"), ("PUT", "/api/v1/projects/{project_id}/automation"),
        ("GET", "/api/v1/projects/{project_id}/model-profiles"), ("PUT", "/api/v1/projects/{project_id}/model-profiles"),
        ("GET", "/api/v1/projects/{project_id}/connections"), ("POST", "/api/v1/projects/{project_id}/connections"),
        ("POST", "/api/v1/connections/{connection_id}/checks"), ("PUT", "/api/v1/connections/{connection_id}/key"),
        ("GET", "/api/v1/projects/{project_id}/mappings"), ("PUT", "/api/v1/projects/{project_id}/mappings"),
        ("GET", "/api/v1/model-credential"), ("PUT", "/api/v1/model-credential"), ("DELETE", "/api/v1/model-credential"),
        ("POST", "/api/v1/model-credential/checks"), ("POST", "/api/v1/model-credential/models"),
        ("DELETE", "/api/v1/model-credential/models/{credential_id}"),
        ("GET", "/api/v1/ai-clients"), ("PUT", "/api/v1/ai-client-policy"), ("PUT", "/api/v1/ai-clients/{key}"),
        ("GET", "/api/v1/mcp-tools"), ("PUT", "/api/v1/mcp-tools/{tool}"),  # the office's MCP tools
        ("DELETE", "/api/v1/ai-clients/{key}/people/{user_id}"),
        ("POST", "/api/v1/ai-clients/{key}/office-clients"), ("POST", "/api/v1/office-clients/{client_id}/secret"),
        ("DELETE", "/api/v1/office-clients/{client_id}"),  # the office's AI assistants (roadmap MR5)
        ("GET", "/api/v1/roles"),  # what each role does (FC6b step 9)
        ("GET", "/api/v1/team-profile"), ("PUT", "/api/v1/team-profile"), ("PUT", "/api/v1/members/{membership_id}/profile"),
        ("PUT", "/api/v1/projects/{project_id}/agents/{desk_key}/profile"),  # the team's profiles (`team_profile.manage`)
    }
