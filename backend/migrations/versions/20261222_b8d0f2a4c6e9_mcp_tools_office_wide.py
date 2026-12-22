"""A tool is switched off for the whole office, not for one assistant: every assistant reads the same tools with the
same person's access. A tool that was off for any assistant stays off for all of them.

Revision ID: b8d0f2a4c6e9
Revises: a7c9e1b3d5f8
Create Date: 2026-12-22 18:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'b8d0f2a4c6e9'
down_revision = 'a7c9e1b3d5f8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Run as the migration role, which owns the table and is not held by its policy.
    op.execute("DELETE FROM tenant_mcp_tools_off a USING tenant_mcp_tools_off b "
               "WHERE a.tenant_id = b.tenant_id AND a.tool_name = b.tool_name AND a.id > b.id")
    op.drop_constraint('uq_tenant_mcp_tools_off', 'tenant_mcp_tools_off', type_='unique')
    op.drop_column('tenant_mcp_tools_off', 'client_id')
    op.create_unique_constraint('uq_tenant_mcp_tools_off', 'tenant_mcp_tools_off', ['tenant_id', 'tool_name'])


def downgrade() -> None:
    op.drop_constraint('uq_tenant_mcp_tools_off', 'tenant_mcp_tools_off', type_='unique')
    op.add_column('tenant_mcp_tools_off', sa.Column('client_id', sa.String(length=255), nullable=False,
                                                    server_default='claude-ai'))
    op.alter_column('tenant_mcp_tools_off', 'client_id', server_default=None)
    op.create_unique_constraint('uq_tenant_mcp_tools_off', 'tenant_mcp_tools_off', ['tenant_id', 'client_id', 'tool_name'])
