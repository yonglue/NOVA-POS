"""add categories table

Revision ID: 43229d693e1b
Revises: 052aed019e72
Create Date: 2026-11-11 22:45:14.257413

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '43229d693e1b'
down_revision: Union[str, Sequence[str], None] = '052aed019e72'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if 'categories' not in inspector.get_table_names():
        op.create_table('categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_categories_name'), 'categories', ['name'], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if 'categories' in inspector.get_table_names():
        op.drop_index(op.f('ix_categories_name'), table_name='categories')
        op.drop_table('categories')
