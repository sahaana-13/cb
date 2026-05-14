"""increase_profile_picture_to_2000

Revision ID: a4531f7af529
Revises: a1327909a603
Create Date: 2025-10-06 20:22:41.431552

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a4531f7af529'
down_revision: Union[str, Sequence[str], None] = 'a1327909a603'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column('users', 'profile_picture',
                   existing_type=sa.VARCHAR(length=1000),
                   type_=sa.VARCHAR(length=2000),
                   existing_nullable=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('users', 'profile_picture',
                   existing_type=sa.VARCHAR(length=2000),
                   type_=sa.VARCHAR(length=1000),
                   existing_nullable=True)
