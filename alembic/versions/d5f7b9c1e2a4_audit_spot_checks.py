"""Audit random spot checks table.

Revision ID: d5f7b9c1e2a4
Revises: c4e8f1a2b3d6
Create Date: 2026-12-30
"""

from alembic import op
import sqlalchemy as sa


revision = "d5f7b9c1e2a4"
down_revision = "c4e8f1a2b3d6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "audit_spot_checks",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("created_by", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("target_type", sa.String(length=20), nullable=False, server_default="ORDER"),
        sa.Column("target_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target_no", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("result", sa.String(length=20), nullable=False, server_default="OK"),
        sa.Column("notes", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("snapshot_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_audit_spot_checks_created_by", "audit_spot_checks", ["created_by"])
    op.create_index("ix_audit_spot_checks_target_type", "audit_spot_checks", ["target_type"])
    op.create_index("ix_audit_spot_checks_target_id", "audit_spot_checks", ["target_id"])
    op.create_index("ix_audit_spot_checks_created_at", "audit_spot_checks", ["created_at"])


def downgrade():
    op.drop_index("ix_audit_spot_checks_created_at", table_name="audit_spot_checks")
    op.drop_index("ix_audit_spot_checks_target_id", table_name="audit_spot_checks")
    op.drop_index("ix_audit_spot_checks_target_type", table_name="audit_spot_checks")
    op.drop_index("ix_audit_spot_checks_created_by", table_name="audit_spot_checks")
    op.drop_table("audit_spot_checks")
