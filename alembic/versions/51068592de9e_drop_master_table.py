"""drop_master_table

Revision ID: 51068592de9e
Revises: 2fbd134bdbe0
Create Date: 2025-11-21 12:16:59.917774

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '51068592de9e'
down_revision: Union[str, Sequence[str], None] = '2fbd134bdbe0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Drop the master table
    op.drop_table('master')


def downgrade() -> None:
    """Downgrade schema."""
    # Recreate the master table if needed to rollback
    op.create_table(
        'master',
        sa.Column('reg_no', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.String(length=150), nullable=False),
        sa.Column('year', sa.String(), nullable=False),
        sa.Column('deptname', sa.String(), nullable=False),
        sa.Column('section', sa.String(length=150), nullable=False),
        sa.Column('email_id', sa.String(length=150), nullable=False),
        sa.Column('mobile_no', sa.String(length=10), nullable=True),
        sa.PrimaryKeyConstraint('reg_no'),
        sa.UniqueConstraint('email_id'),
        sa.UniqueConstraint('mobile_no')
    )
    op.create_index(op.f('ix_master_email_id'), 'master', ['email_id'], unique=False)
