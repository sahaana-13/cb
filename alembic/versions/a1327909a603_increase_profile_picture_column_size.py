"""increase_profile_picture_column_size

Revision ID: a1327909a603
Revises: remove_regno_unique
Create Date: 2025-10-06 20:01:22.443706

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1327909a603'
down_revision: Union[str, Sequence[str], None] = 'remove_regno_unique'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Increase profile_picture column size from 255 to 1000 characters
    op.alter_column('users', 'profile_picture',
                   existing_type=sa.VARCHAR(length=255),
                   type_=sa.VARCHAR(length=1000),
                   existing_nullable=True)


def downgrade() -> None:
    """Downgrade schema."""
    # Revert profile_picture column size back to 255 characters
    op.alter_column('users', 'profile_picture',
                   existing_type=sa.VARCHAR(length=1000),
                   type_=sa.VARCHAR(length=255),
                   existing_nullable=True)
