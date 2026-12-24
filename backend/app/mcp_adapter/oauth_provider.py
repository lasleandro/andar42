"""The MCP SDK's authorization-server protocol, backed by `services/oauth_server.py` (ported from Kirya Core's
`mcp_adapter/oauth_provider.py`).

The SDK owns the protocol (metadata, PKCE, redirect matching, error shapes); this class translates between its models
and the platform's tables, running each database call on a worker thread. `authorize` authenticates nobody: it records
a pending request and sends the browser to the consent page, where the person signs in and decides.
"""

from __future__ import annotations

from functools import partial
from typing import Any, Callable, TypeVar
from urllib.parse import urlencode

import anyio
from mcp.server.auth.provider import (AccessToken, AuthorizationCode, AuthorizationParams, AuthorizeError, RefreshToken,
                                      RegistrationError, TokenError, TokenVerifier)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from pydantic import AnyUrl

from ..config import Settings
from ..services import oauth_server
from ..services.oauth_server import IssuedTokens, OAuthServerError, Sessions

T = TypeVar("T")


async def in_thread(function: Callable[..., T], *args: Any) -> T:
    return await anyio.to_thread.run_sync(partial(function, *args))


def mcp_resource(settings: Settings) -> str:
    """The protected resource: the MCP endpoint's public address."""
    return f"{settings.public_base_url.rstrip('/')}/mcp/"


BUILDER_PATH = "/mcp-build"


def builder_resource(settings: Settings) -> str | None:
    """The template builder's public address (roadmap BM), when it is on."""
    if not (settings.mcp_enabled and settings.mcp_builder_enabled):
        return None
    return f"{settings.public_base_url.rstrip('/')}{BUILDER_PATH}/"


def _token(issued: IssuedTokens) -> OAuthToken:
    return OAuthToken(access_token=issued.access_token, token_type="Bearer", expires_in=issued.expires_in,
                      scope=issued.scope, refresh_token=issued.refresh_token)


class Andar42OAuthProvider:
    """`OAuthAuthorizationServerProvider` for the platform's sign-in and tenants."""

    def __init__(self, settings: Settings, sessions: Sessions):
        self.settings, self.sessions = settings, sessions

    def _with_db(self, function: Callable[..., T], *args: Any) -> T:
        with self.sessions() as db:
            return function(db, *args)

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        def load(db):
            client = oauth_server.get_client(db, client_id)
            if client is None:
                return None
            return OAuthClientInformationFull(
                client_id=client.client_id, client_name=client.client_name,
                redirect_uris=[AnyUrl(uri) for uri in client.redirect_uris], token_endpoint_auth_method="none",
                grant_types=["authorization_code", "refresh_token"], response_types=["code"],
                scope=client.scopes)

        return await in_thread(self._with_db, load)

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        raise RegistrationError(error="invalid_client_metadata", error_description="Dynamic registration is not enabled")

    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        def start(db):
            return oauth_server.start_authorization(
                db, client_id=client.client_id, scopes=params.scopes or [], redirect_uri=str(params.redirect_uri),
                explicit=params.redirect_uri_provided_explicitly, code_challenge=params.code_challenge,
                state=params.state, resource=params.resource, mcp_resource=mcp_resource(self.settings),
                builder_resource=builder_resource(self.settings))

        try:
            request_id = await in_thread(self._with_db, start)
        except OAuthServerError as exc:
            raise AuthorizeError(error=exc.code, error_description=str(exc)) from exc
        return f"{self.settings.frontend_url.rstrip('/')}/oauth/consent?{urlencode({'request_id': request_id})}"

    async def load_authorization_code(self, client: OAuthClientInformationFull, authorization_code: str
                                      ) -> AuthorizationCode | None:
        loaded = await in_thread(oauth_server.load_code, self.sessions, client.client_id, authorization_code)
        if loaded is None:
            return None
        return AuthorizationCode(code=authorization_code, **(loaded | {"redirect_uri": AnyUrl(loaded["redirect_uri"])}))

    async def exchange_authorization_code(self, client: OAuthClientInformationFull,
                                          authorization_code: AuthorizationCode) -> OAuthToken:
        try:
            return _token(await in_thread(oauth_server.exchange_code, self.sessions, client.client_id,
                                          authorization_code.code, self.settings.oauth_access_token_minutes,
                                          self.settings.oauth_refresh_token_days))
        except OAuthServerError as exc:
            raise TokenError(error="invalid_grant", error_description=str(exc)) from exc

    async def load_refresh_token(self, client: OAuthClientInformationFull, refresh_token: str) -> RefreshToken | None:
        loaded = await in_thread(oauth_server.load_refresh, self.sessions, client.client_id, refresh_token)
        return RefreshToken(token=refresh_token, client_id=client.client_id, **loaded) if loaded else None

    async def exchange_refresh_token(self, client: OAuthClientInformationFull, refresh_token: RefreshToken,
                                     scopes: list[str]) -> OAuthToken:
        try:
            return _token(await in_thread(oauth_server.exchange_refresh, self.sessions, client.client_id,
                                          refresh_token.token, self.settings.oauth_access_token_minutes,
                                          self.settings.oauth_refresh_token_days))
        except OAuthServerError as exc:
            raise TokenError(error="invalid_grant", error_description=str(exc)) from exc

    async def load_access_token(self, token: str) -> AccessToken | None:
        return await Andar42TokenVerifier(self.sessions).verify_token(token)

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        await in_thread(oauth_server.revoke, self.sessions, token.token)


class Andar42TokenVerifier(TokenVerifier):
    """The servers' side: a live access token, of a client still permitted, and who it acts for. Each server then
    requires its own scope (`/mcp/` the offices', `/mcp-build/` the builder's), so a token opens one of them only."""

    def __init__(self, sessions: Sessions):
        self.sessions = sessions

    async def verify_token(self, token: str) -> AccessToken | None:
        owner = await in_thread(oauth_server.access_owner, self.sessions, token)
        if owner is None:
            return None
        return AccessToken(token=token, client_id=owner.client_id, scopes=list(owner.scopes), subject=str(owner.user_id),
                           expires_at=int(owner.expires_at.timestamp()),
                           claims={"tenant_id": owner.tenant_id, "user_id": owner.user_id})
