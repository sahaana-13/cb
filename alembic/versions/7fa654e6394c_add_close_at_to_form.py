"""add_close_at_to_form

Revision ID: 7fa654e6394c
Revises: 23c9224acc7b
Create Date: 2025-11-17 22:10:41.706269

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7fa654e6394c'
down_revision: Union[str, Sequence[str], None] = '23c9224acc7b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Check if table exists
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    
    if 'form' in inspector.get_table_names():
        # Add close_at column
        op.add_column('form', sa.Column('close_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # Check if table exists
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    
    if 'form' in inspector.get_table_names():
        # Drop close_at column
        op.drop_column('form', 'close_at')
