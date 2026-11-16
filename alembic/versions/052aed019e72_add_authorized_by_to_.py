"""add authorized_by to inventorytransaction

Revision ID: 052aed019e72
Revises: 2851c6d0c3cd
Create Date: 2026-11-11 21:42:58.828311

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '052aed019e72'
down_revision: Union[str, Sequence[str], None] = '2851c6d0c3cd'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [c['name'] for c in inspector.get_columns('inventorytransaction')]
    if 'authorized_by' not in columns:
        op.add_column('inventorytransaction', sa.Column('authorized_by', sa.String(length=100), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [c['name'] for c in inspector.get_columns('inventorytransaction')]
    if 'authorized_by' in columns:
        op.drop_column('inventorytransaction', 'authorized_by')
