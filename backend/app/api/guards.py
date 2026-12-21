"""Guards shared by the administration routes: the role, then CSRF and a rate limit on every write."""

from __future__ import annotations

from fastapi import Depends, Request

from ..core.access import Principal, require_access
from ..services.csrf import require_csrf_header
from ..services.rate_limit import check_rate_limit

ADMIN_WRITES_PER_MINUTE = 60
_ADMIN_WRITE_BUCKETS: dict = {}

tenant_admin = require_access("tenant_admin")


def tenant_admin_write(request: Request, principal: Principal = Depends(tenant_admin)) -> Principal:
    """A tenant administrator's write: CSRF checked, and at most `ADMIN_WRITES_PER_MINUTE` per person and tenant."""
    require_csrf_header(request)
    check_rate_limit(_ADMIN_WRITE_BUCKETS, (principal.tenant_id, principal.user_id), max_requests=ADMIN_WRITES_PER_MINUTE,
                     window_seconds=60)
    return principal
