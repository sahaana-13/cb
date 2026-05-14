"""add_event_capacity

Revision ID: e00cddfb037e
Revises: a4531f7af529
Create Date: 2025-10-09 14:15:04.122026

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e00cddfb037e'
down_revision: Union[str, Sequence[str], None] = 'a4531f7af529'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add capacity column to events table
    op.add_column('events', sa.Column('capacity', sa.Integer(), nullable=True))
    
    # Set specific capacity values for existing events
    op.execute("""
        UPDATE events SET capacity = CASE 
            WHEN event_id = 2 THEN 40
            WHEN event_id = 3 THEN 40
            WHEN event_id = 4 THEN 40
            WHEN event_id = 5 THEN 40
            WHEN event_id = 6 THEN 40
            WHEN event_id = 7 THEN 50
            WHEN event_id = 8 THEN 50
            WHEN event_id = 9 THEN 30
            WHEN event_id = 10 THEN 40
            ELSE 50
        END
    """)


def downgrade() -> None:
    """Downgrade schema."""
    # Remove capacity column
    op.drop_column('events', 'capacity')
