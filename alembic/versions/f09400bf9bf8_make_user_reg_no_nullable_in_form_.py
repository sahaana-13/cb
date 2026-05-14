"""make user_reg_no nullable in form_response

Revision ID: f09400bf9bf8
Revises: 51068592de9e
Create Date: 2026-01-27 22:35:11.191792

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f09400bf9bf8'
down_revision: Union[str, Sequence[str], None] = '51068592de9e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column('form_response', 'user_reg_no',
                    existing_type=sa.String(20),
                    nullable=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('form_response', 'user_reg_no',
                    existing_type=sa.String(20),
                    nullable=False)
