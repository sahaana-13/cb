"""drop_proshow_attendance_table

Revision ID: 2fbd134bdbe0
Revises: 7fa654e6394c
Create Date: 2025-11-21 12:10:27.859642

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2fbd134bdbe0'
down_revision: Union[str, Sequence[str], None] = '7fa654e6394c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Drop the proshow_attendance table
    op.drop_table('proshow_attendance')


def downgrade() -> None:
    """Downgrade schema."""
    # Recreate the proshow_attendance table if needed to rollback
    op.create_table(
        'proshow_attendance',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('reg_no', sa.String(length=20), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('email_id', sa.String(length=150), nullable=False),
        sa.Column('check_in_time', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
