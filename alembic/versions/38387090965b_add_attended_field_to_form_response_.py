"""Add attended field to form_response table

Revision ID: 38387090965b
Revises: 9079d6724905
Create Date: 2025-11-07 22:30:30.040025

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '38387090965b'
down_revision: Union[str, Sequence[str], None] = '9079d6724905'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('form_response', sa.Column('attended', sa.Boolean(), nullable=False, server_default='false'))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('form_response', 'attended')
