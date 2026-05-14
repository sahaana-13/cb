"""add_modified_by_and_update_created_by_fk

Revision ID: 23c9224acc7b
Revises: remove_sheets_sync
Create Date: 2025-11-16 11:55:04.856966

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '23c9224acc7b'
down_revision: Union[str, Sequence[str], None] = 'remove_sheets_sync'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Check if table exists
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    
    if 'form' in inspector.get_table_names():
        # First, get a valid op_user email to use as default
        result = bind.execute(sa.text("SELECT email_id FROM op_users LIMIT 1"))
        default_email = result.scalar()
        
        if not default_email:
            # If no op_users exist, create a system user
            bind.execute(sa.text(
                "INSERT INTO op_users (email_id, name, profile_picture) "
                "VALUES ('system@admin.com', 'System Admin', NULL) "
                "ON CONFLICT (email_id) DO NOTHING"
            ))
            default_email = 'system@admin.com'
        
        # Update existing forms to use a valid email if they don't already
        bind.execute(sa.text(
            f"UPDATE form SET created_by = :default_email "
            f"WHERE created_by NOT IN (SELECT email_id FROM op_users)"
        ), {"default_email": default_email})
        
        # Alter created_by column to match op_users.email_id length
        op.alter_column('form', 'created_by',
                       existing_type=sa.String(50),
                       type_=sa.String(150),
                       nullable=False)
        
        # Add modified_by column
        op.add_column('form', sa.Column('modified_by', sa.String(150), nullable=True))
        
        # Add foreign key constraints
        op.create_foreign_key(
            'fk_form_created_by_op_users',
            'form', 'op_users',
            ['created_by'], ['email_id']
        )
        
        op.create_foreign_key(
            'fk_form_modified_by_op_users',
            'form', 'op_users',
            ['modified_by'], ['email_id']
        )


def downgrade() -> None:
    """Downgrade schema."""
    # Check if table exists
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    
    if 'form' in inspector.get_table_names():
        # Drop foreign key constraints
        op.drop_constraint('fk_form_modified_by_op_users', 'form', type_='foreignkey')
        op.drop_constraint('fk_form_created_by_op_users', 'form', type_='foreignkey')
        
        # Drop modified_by column
        op.drop_column('form', 'modified_by')
        
        # Revert created_by column back to original size
        op.alter_column('form', 'created_by',
                       existing_type=sa.String(150),
                       type_=sa.String(50),
                       nullable=False)
