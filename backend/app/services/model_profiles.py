"""Which of the tenant's models each model profile of a project's template uses (roadmap MS5).

A template's steps that work with the model may name a profile (`model: careful`), declared in its `template.yaml`
with what it is for. The project maps each profile to one of the tenant's registered models, in
`settings.model_profiles` (`{profile: model}`); a profile not mapped uses the tenant's default model
(`services/model_calls.py`). The tenant's administrator changes the mapping, recorded in the trail (decision D-4).

Beside the profiles, the project's model calls of the last days are summed per step: the tokens each step spends,
and with which model, which tells whether a profile's model is worth what it costs.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import FlowRun, ModelCall, Project
from . import model_calls
from .audit import record_event
from .templates import template_model_profiles, template_ref

SETTING = model_calls.PROFILES_SETTING
#: The days of model calls the per-step sums cover.
USAGE_DAYS = 30


class ProfileRefused(Exception):
    """A mapping that cannot be set: the template declares no such profile, or the tenant has no such model."""


def mapping(project: Project) -> dict[str, str]:
    return dict((project.settings or {}).get(SETTING) or {})


def usage(db: Session, project: Project) -> list[dict[str, Any]]:
    """The project's model calls of the last `USAGE_DAYS` days, summed per step and model."""
    since = datetime.now(timezone.utc) - timedelta(days=USAGE_DAYS)
    runs = select(FlowRun.id).where(FlowRun.project_id == project.id)
    rows = db.execute(select(ModelCall.flow_key, ModelCall.node, ModelCall.profile, ModelCall.model, func.count(),
                             func.sum(ModelCall.input_tokens), func.sum(ModelCall.output_tokens))
                      .where(ModelCall.run_id.in_(runs), ModelCall.node.is_not(None), ModelCall.created_at >= since)
                      .group_by(ModelCall.flow_key, ModelCall.node, ModelCall.profile, ModelCall.model)
                      .order_by(ModelCall.flow_key, ModelCall.node, ModelCall.model))
    return [{"flow": flow, "node": node, "profile": profile, "model": model, "calls": calls,
             "input_tokens": int(spent_in or 0), "output_tokens": int(spent_out or 0)}
            for flow, node, profile, model, calls, spent_in, spent_out in rows]


def profiles(db: Session, project: Project) -> dict[str, Any]:
    """The template's profiles with the model each uses (None: the default), the tenant's models, and the usage."""
    chosen = mapping(project)
    registered = model_calls.credentials(db, project.tenant_id)
    default = next((c.model for c in registered if c.is_default), None)
    return {"profiles": [{"key": key, "description": description, "model": chosen.get(key)}
                         for key, description in template_model_profiles(template_ref(project)).items()],
            "models": [c.model for c in registered], "default": default, "usage": usage(db, project)}


def set_profile(db: Session, user_id: int, project: Project, profile: str, model: str | None) -> None:
    """Map `profile` to the tenant's registered `model`, or back to the default model (None). Audited with the old
    and new models; the caller commits."""
    if profile not in template_model_profiles(template_ref(project)):
        raise ProfileRefused(f"the template declares no model profile {profile}")
    if model is not None and model_calls.credential(db, project.tenant_id, model) is None:
        raise ProfileRefused(f"{model} is not one of the tenant's models")
    chosen = mapping(project)
    before = chosen.get(profile)
    if model is None:
        chosen.pop(profile, None)
    else:
        chosen[profile] = model
    project.settings = {**(project.settings or {}), SETTING: chosen}
    record_event(db, tenant_id=project.tenant_id, actor_user_id=user_id, action="project.model_profile_set",
                 resource_type="project", resource_id=project.id,
                 details={"profile": profile, "old": before, "new": model})
