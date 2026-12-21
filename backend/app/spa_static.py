"""Static serving of a built single-page application with a client-route fallback.

The Web App serves the frontend from the API process (ported from Kirya Core).
"""

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

# First path segments owned by the server or the bundle: an unknown path under
# them is a real 404, never the app shell (a stale chunk must not get HTML).
_NON_ROUTE_SEGMENTS = frozenset({"api", "mcp", "assets", "health"})


class SpaStaticFiles(StaticFiles):
    """Serve bundle files; answer every client route with index.html."""

    def __init__(self, *, directory: str) -> None:
        super().__init__(directory=directory)

    async def get_response(self, path: str, scope: Scope) -> Response:
        if path in (".", "index.html"):
            return await self._app_shell(scope)
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or path.split("/", 1)[0] in _NON_ROUTE_SEGMENTS:
                raise
        return await self._app_shell(scope)

    async def _app_shell(self, scope: Scope) -> Response:
        response = await super().get_response("index.html", scope)
        # Asset names are content-hashed; only the shell must be revalidated
        # so a new deploy is picked up on the next load.
        response.headers["Cache-Control"] = "no-cache"
        return response
