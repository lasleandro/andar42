"""Short-lived cache of a federated provider's public signing keys, used by the Google sign-in (ported as-is from Kirya Core).

The key location is always fixed by the platform registration, never by token content. A key is served from memory for a
few minutes; a token whose `kid` is not cached, or whose signature does not verify against a cached key, triggers one
fresh fetch, so a key rollover is honored at once and an ordinary sign-in makes no network call for the keys.
"""
import threading
import time

import httpx

from ..core import crypto

CACHE_SECONDS = 300.0
_MAX_ENTRIES = 16
_lock = threading.Lock()
_cache: dict[str, tuple[float, list]] = {}


def _fetch(url: str, timeout: int) -> list:
    response = httpx.get(url, timeout=timeout, follow_redirects=False)
    response.raise_for_status()
    keys = response.json().get("keys", [])
    if not isinstance(keys, list):
        raise ValueError("Invalid key set")
    with _lock:
        if url not in _cache and len(_cache) >= _MAX_ENTRIES:
            _cache.pop(min(_cache, key=lambda name: _cache[name][0]))
        _cache[url] = (time.monotonic(), keys)
    return keys


def _select(keys: list, kid: str, accept) -> dict:
    matches = [key for key in keys if isinstance(key, dict) and key.get("kid") == kid and accept(key)]
    if len(matches) != 1:
        raise ValueError("Unknown signing key")
    return matches[0]


def decode(token: str, url: str, timeout: int, kid: str, accept, **decode_args) -> dict:
    """Verify `token` with the key of `kid` published at `url`, refreshing the cache once when that cannot succeed.

    ``decode_args`` are the arguments of `crypto.jwk.verify` (algorithms, audience, issuer, require, access_token, ...).
    A refused claim (expired, audience, issuer, a missing claim) is final; anything else (a signature that does not verify,
    an unknown key) may be a key rollover, so the keys are fetched once more."""
    with _lock:
        entry = _cache.get(url)
    if entry is not None and time.monotonic() - entry[0] < CACHE_SECONDS:
        try:
            return crypto.jwk.verify(token, _select(entry[1], kid, accept), **decode_args)
        except crypto.TokenClaimsError:
            raise
        except (crypto.TokenError, ValueError):
            pass  # unknown kid or a rotated key: fetch once below
    return crypto.jwk.verify(token, _select(_fetch(url, timeout), kid, accept), **decode_args)


def clear() -> None:
    with _lock:
        _cache.clear()
