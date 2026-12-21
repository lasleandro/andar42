"""A tenant's secrets (for example its Gemini key, BYOK): the value in the secret store, a reference in the database.

One reference per (tenant, purpose, label). Storing again replaces the value: the new one is written first, and the
old one is deleted from the store only after the transaction commits, so a failed commit never loses the secret in
use. The trail records the purpose and the label, never the value. Reads go through the tenant's row-level security.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from sqlalchemy import event
from sqlalchemy.orm import Session

from ..models import SecretReference
from .audit import record_event
from .connector_secrets import SecretBinding, SecretStore, SecretStoreError, get_secret_store

logger = logging.getLogger(__name__)

NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")


def _reference(db: Session, tenant_id: int, purpose: str, label: str) -> SecretReference | None:
    return db.query(SecretReference).filter(SecretReference.tenant_id == tenant_id, SecretReference.purpose == purpose,
                                            SecretReference.label == label).one_or_none()


_PENDING = "secret_deletions"


def _delete_after_commit(db: Session, store: SecretStore, binding: SecretBinding) -> None:
    db.info.setdefault(_PENDING, []).append((store, binding))


@event.listens_for(Session, "after_commit")
def _delete_replaced_values(session: Session) -> None:
    for store, binding in session.info.pop(_PENDING, []):
        try:
            store.delete(binding)
        except SecretStoreError:  # the commit stands; the old value is left behind in the store, not in use
            logger.warning("a replaced secret value could not be deleted from the %s store", binding.provider)


@event.listens_for(Session, "after_rollback")
def _keep_values_on_rollback(session: Session) -> None:
    session.info.pop(_PENDING, None)


def store_secret(db: Session, *, tenant_id: int, actor_user_id: int | None, purpose: str, label: str, value: str,
                 store: SecretStore | None = None) -> SecretReference:
    """Keep `value` for the tenant; the caller commits. Raises ValueError on an invalid purpose or label."""
    if not NAME_PATTERN.fullmatch(purpose) or not NAME_PATTERN.fullmatch(label):
        raise ValueError("invalid secret purpose or label")
    store = store or get_secret_store()
    binding = store.put(value)
    try:
        reference = _reference(db, tenant_id, purpose, label)
        if reference is None:
            reference = SecretReference(tenant_id=tenant_id, purpose=purpose, label=label, created_by=actor_user_id,
                                        provider=binding.provider, binding_id=binding.binding_id)
            db.add(reference)
            action = "secret.stored"
        else:
            _delete_after_commit(db, store, SecretBinding(reference.provider, reference.binding_id))
            reference.provider, reference.binding_id = binding.provider, binding.binding_id
            reference.rotated_at = datetime.now(timezone.utc)
            action = "secret.rotated"
        db.flush()
        record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action=action, resource_type="secret_reference",
                     resource_id=reference.id, details={"purpose": purpose, "label": label})
    except Exception:
        store.delete(binding)  # nothing refers to it
        raise
    return reference


def resolve_secret(db: Session, *, tenant_id: int, purpose: str, label: str, store: SecretStore | None = None) -> str | None:
    """The value, for backend use only; None when the tenant has no such secret."""
    reference = _reference(db, tenant_id, purpose, label)
    if reference is None:
        return None
    return (store or get_secret_store()).resolve(SecretBinding(reference.provider, reference.binding_id))


def delete_secret(db: Session, *, tenant_id: int, actor_user_id: int | None, purpose: str, label: str,
                  store: SecretStore | None = None) -> bool:
    """Forget the secret; the value leaves the store after the commit. False when there was none."""
    reference = _reference(db, tenant_id, purpose, label)
    if reference is None:
        return False
    _delete_after_commit(db, store or get_secret_store(), SecretBinding(reference.provider, reference.binding_id))
    record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action="secret.deleted",
                 resource_type="secret_reference", resource_id=reference.id, details={"purpose": purpose, "label": label})
    db.delete(reference)
    return True
