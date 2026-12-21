"""Per-request origin, captured once and read by the audit writers (ported from Kirya Core).

Every state-changing operation records who, what, when and from where. The middleware records the caller's address
once per request into a `ContextVar`, and a SQLAlchemy `before_insert` listener stamps it onto every `AuditEvent`
that does not set it explicitly.

`X-Forwarded-For` is honoured only when the request arrives from a configured
trusted proxy. Anything else would let a caller choose what the trail says
about where they came from, which is worse than recording nothing.
"""

from __future__ import annotations

import ipaddress
from contextvars import ContextVar

from ..config import get_settings

#: The client address for the request being handled, or None outside one
#: (background workers, the MCP session manager, startup tasks).
_client_address: ContextVar[str | None] = ContextVar("audit_client_address", default=None)
_user_agent: ContextVar[str | None] = ContextVar("audit_user_agent", default=None)


def require_trusted_proxy_cidrs(value: str) -> None:
    """Reject missing or broad proxy trust before the container accepts traffic."""
    entries = value.split(",")
    if not value.strip() or any(not entry.strip() for entry in entries):
        raise ValueError("TRUSTED_PROXY_CIDRS requires explicit ingress peer IPs or CIDRs")
    for entry in entries:
        try:
            network = ipaddress.ip_network(entry.strip())
        except ValueError as exc:
            raise ValueError("TRUSTED_PROXY_CIDRS contains an invalid IP or CIDR") from exc
        if network.prefixlen == 0:
            raise ValueError("TRUSTED_PROXY_CIDRS cannot trust every address")

MAX_ADDRESS_LENGTH = 64
MAX_USER_AGENT_LENGTH = 256


def _trusted_networks() -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    # TRUSTED_PROXY_CIDRS in `.env`. Empty by default: with no proxy declared, no forwarded header is ever believed.
    raw = get_settings().trusted_proxy_cidrs.strip()
    if not raw:
        return []
    networks = []
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            continue  # a malformed CIDR trusts nothing, rather than everything
    return networks


def is_trusted_proxy(address: str | None) -> bool:
    if not address:
        return False
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(parsed in network for network in _trusted_networks())


def resolve_client_address(peer: str | None, forwarded_for: str | None) -> str | None:
    """The address to record: the peer, or the forwarded origin behind a
    trusted proxy.

    `X-Forwarded-For` is a client-supplied header. Believing it from an
    untrusted peer would let anyone write any address into the audit trail,
    so the peer has to be a declared proxy before the header counts.
    """
    if forwarded_for and is_trusted_proxy(peer):
        origin = _forwarded_origin(forwarded_for)
        if origin:
            return origin[:MAX_ADDRESS_LENGTH]
    return peer[:MAX_ADDRESS_LENGTH] if peer else None


def _forwarded_origin(forwarded_for: str) -> str | None:
    """The first hop, read from the right, that is not a trusted proxy.

    Each proxy *appends* the address it received the request from, so only
    the right-hand end of the header was written by infrastructure we trust;
    the left-most entry is whatever the client chose to send. A caller
    sending `X-Forwarded-For: 10.0.0.1` through the proxy would otherwise
    write that address into every audit row (PR #8 review roadmap, P2.1).
    An entry that is not an IP address ends the walk: nothing to its left
    can be trusted either, so the peer is recorded instead.
    """
    hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
    origin = None
    for hop in reversed(hops):
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            return None
        origin = hop
        if not is_trusted_proxy(hop):
            return hop
    # Every hop is a trusted proxy: the left-most is the closest to the client.
    return origin


def set_request_origin(client_address: str | None, user_agent: str | None) -> None:
    _client_address.set(client_address)
    _user_agent.set(user_agent[:MAX_USER_AGENT_LENGTH] if user_agent else None)


def current_client_address() -> str | None:
    return _client_address.get()


def current_user_agent() -> str | None:
    return _user_agent.get()


def clear_request_origin() -> None:
    """Used by tests; requests get a fresh context automatically."""
    _client_address.set(None)
    _user_agent.set(None)
