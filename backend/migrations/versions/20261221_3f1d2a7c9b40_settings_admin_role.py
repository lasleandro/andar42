"""Access grants: the gestor de configuração (`settings_admin`), a second tenant-wide role (roadmap FC6b step 0).

Revision ID: 3f1d2a7c9b40
Revises: ab8932c0299d
Create Date: 2026-12-21 17:00:00
"""
from alembic import op


revision = '3f1d2a7c9b40'
down_revision = 'ab8932c0299d'
branch_labels = None
depends_on = None

_ROLES = "'tenant_admin', 'settings_admin', 'project_admin', 'operator', 'external_approver', 'auditor'"
_OLD_ROLES = "'tenant_admin', 'project_admin', 'operator', 'external_approver', 'auditor'"


def _replace(role_list: str, scope: str) -> None:
    op.drop_constraint('ck_access_grants_role', 'access_grants', type_='check')
    op.drop_constraint('ck_access_grants_scope', 'access_grants', type_='check')
    op.create_check_constraint('ck_access_grants_role', 'access_grants', f"role IN ({role_list})")
    op.create_check_constraint('ck_access_grants_scope', 'access_grants', scope)


def upgrade() -> None:
    _replace(_ROLES, "(role IN ('tenant_admin', 'settings_admin')) = (project_id IS NULL)")


def downgrade() -> None:
    op.execute("DELETE FROM access_grants WHERE role = 'settings_admin'")
    _replace(_OLD_ROLES, "(role = 'tenant_admin') = (project_id IS NULL)")
