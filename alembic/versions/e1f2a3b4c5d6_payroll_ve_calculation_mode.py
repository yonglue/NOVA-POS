"""Payroll VE calculation cutover: explicit per-period calculation mode.

Revision ID: e1f2a3b4c5d6
Revises: d0e1f2a3b4c5
Create Date: 2026-11-29

LEGACY 保留旧 gross 口径，避免历史/未启用参数的公司被新引擎静默改写；
VE_LEGAL 才走 LOTTT 引擎并写组件、双币净额和成本。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel

revision: str = "e1f2a3b4c5d6"
down_revision: Union[str, Sequence[str], None] = "d0e1f2a3b4c5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "payroll_period",
        sa.Column(
            "calculation_mode",
            sqlmodel.sql.sqltypes.AutoString(length=16),
            nullable=False,
            server_default="LEGACY",
        ),
    )


def downgrade() -> None:
    op.drop_column("payroll_period", "calculation_mode")
