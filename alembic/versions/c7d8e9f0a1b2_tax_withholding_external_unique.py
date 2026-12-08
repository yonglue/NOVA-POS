"""代扣凭证外部来源幂等唯一索引

Revision ID: c7d8e9f0a1b2
Revises: f6a7b8c9d0e1
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c7d8e9f0a1b2"
down_revision: Union[str, Sequence[str], None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEX_NAME = "uq_tax_withholding_channel_external"


def upgrade() -> None:
    bind = op.get_bind()
    duplicate = bind.execute(
        sa.text(
            """
            SELECT source_channel, external_id, COUNT(*) AS total
            FROM tax_withholding_record
            WHERE external_id IS NOT NULL
            GROUP BY source_channel, external_id
            HAVING COUNT(*) > 1
            LIMIT 1
            """
        )
    ).first()
    if duplicate is not None:
        raise RuntimeError(
            "No se puede crear el índice único de retenciones externas: "
            f"source_channel={duplicate[0]!r}, external_id={duplicate[1]!r} "
            f"tiene {duplicate[2]} filas. Limpie los duplicados antes de migrar."
        )

    op.create_index(
        INDEX_NAME,
        "tax_withholding_record",
        ["source_channel", "external_id"],
        unique=True,
        sqlite_where=sa.text("external_id IS NOT NULL"),
        postgresql_where=sa.text("external_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index(INDEX_NAME, table_name="tax_withholding_record")
