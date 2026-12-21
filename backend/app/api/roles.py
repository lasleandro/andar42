"""What each role does, for the settings' roles page (`/api/v1/roles`, roadmap FC6b step 9).

Read only, for the office's administrator and gestor de configuração: the access roles with their actions and
holders, and each project's functions with their tasks, desks and the tools the flow uses after each decision. No
case data. The service is `services/role_catalog.py`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..core.database import get_db
from ..services import role_catalog
from .guards import settings_admin

router = APIRouter(prefix="/api/v1/roles", tags=["roles"])


@router.get("")
def list_roles(principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """The access roles and the functions of the tenant's projects."""
    return {"data": role_catalog.catalogue(db, principal.tenant_id)}
