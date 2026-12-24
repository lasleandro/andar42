"""The office's words the screens look up by key (roadmap WB5): `/api/v1/words`.

For each project of the session's tenant, the names of its functions, the labels of its decisions and what each
capability does, resolved by `services/labels.py` (the tenant's label, then the template's, then the platform's) in
the reader's locale. Every signed-in member reads them: they are the words of screens they already see.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..models import Project
from ..services.labels import CAPABILITY_WORDS, Words

router = APIRouter(prefix="/api/v1/words", tags=["words"])

#: A tenant has few projects; the list is capped all the same.
MAX_PROJECTS = 50


@router.get("")
def office_words(locale: Literal["pt-BR", "en-US"] = Query("pt-BR"), principal: Principal = Depends(get_principal),
                 db: Session = Depends(get_db)) -> dict:
    """The words of each project by id, and the platform's capability words for a screen with no project."""
    projects = (db.query(Project).filter(Project.tenant_id == principal.tenant_id).order_by(Project.id)
                .limit(MAX_PROJECTS).all())
    return {"data": {"projects": {str(project.id): Words(project, locale).bundle() for project in projects},
                     "capabilities": {key: words[locale] for key, words in CAPABILITY_WORDS.items()}}}
