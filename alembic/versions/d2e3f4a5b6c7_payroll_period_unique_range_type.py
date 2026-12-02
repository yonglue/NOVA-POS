"""payroll period unique range + type

Revision ID: d2e3f4a5b6c7
Revises: b7f3c9e1a2d4
Create Date: 2026-12-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d2e3f4a5b6c7"
down_revision: Union[str, Sequence[str], None] = "b7f3c9e1a2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NAME = "uq_payroll_period_range_type"


def upgrade() -> None:
    bind = op.get_bind()
    names = {
        constraint["name"]
        for constraint in sa.inspect(bind).get_unique_constraints("payroll_period")
    }
    if NAME in names:
        return
    with op.batch_alter_table("payroll_period") as batch:
        batch.create_unique_constraint(
            NAME,
            ["period_start", "period_end", "period_type"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    names = {
        constraint["name"]
        for constraint in sa.inspect(bind).get_unique_constraints("payroll_period")
    }
    if NAME not in names:
        return
    with op.batch_alter_table("payroll_period") as batch:
        batch.drop_constraint(NAME, type_="unique")
