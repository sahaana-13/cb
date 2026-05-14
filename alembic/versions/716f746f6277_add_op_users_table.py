"""add_op_users_table

Revision ID: 716f746f6277
Revises: 38387090965b
Create Date: 2025-11-14 22:21:12.380209

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '716f746f6277'
down_revision: Union[str, Sequence[str], None] = '38387090965b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create op_users table only
    op.create_table('op_users',
        sa.Column('email_id', sa.String(length=150), nullable=False),
        sa.Column('profile_picture', sa.String(length=2000), nullable=True),
        sa.Column('name', sa.String(length=150), nullable=True),
        sa.Column('createdat', sa.TIMESTAMP(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.Column('modifiedat', sa.TIMESTAMP(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.PrimaryKeyConstraint('email_id')
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Drop op_users table
    op.drop_table('op_users')