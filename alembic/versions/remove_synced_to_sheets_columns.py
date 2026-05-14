"""remove synced_to_sheets columns

Revision ID: remove_sheets_sync
Revises: 716f746f6277
Create Date: 2025-11-15 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision = 'remove_sheets_sync'
down_revision = '716f746f6277'
branch_labels = None
depends_on = None


def upgrade():
    # Get connection to check if tables and columns exist
    conn = op.get_bind()
    inspector = inspect(conn)
    
    # Remove synced_to_sheets column from registration table if it exists
    if 'registration' in inspector.get_table_names():
        columns = [col['name'] for col in inspector.get_columns('registration')]
        if 'synced_to_sheets' in columns:
            op.drop_column('registration', 'synced_to_sheets')
    
    # Remove synced_to_sheets column from team_registration table if it exists
    if 'team_registration' in inspector.get_table_names():
        columns = [col['name'] for col in inspector.get_columns('team_registration')]
        if 'synced_to_sheets' in columns:
            op.drop_column('team_registration', 'synced_to_sheets')
    
    # Remove synced_to_sheets column from form_response table if it exists
    if 'form_response' in inspector.get_table_names():
        columns = [col['name'] for col in inspector.get_columns('form_response')]
        if 'synced_to_sheets' in columns:
            op.drop_column('form_response', 'synced_to_sheets')


def downgrade():
    # Get connection to check if tables exist
    conn = op.get_bind()
    inspector = inspect(conn)
    
    # Add back synced_to_sheets column to registration table if table exists
    if 'registration' in inspector.get_table_names():
        op.add_column('registration', sa.Column('synced_to_sheets', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    
    # Add back synced_to_sheets column to team_registration table if table exists
    if 'team_registration' in inspector.get_table_names():
        op.add_column('team_registration', sa.Column('synced_to_sheets', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    
    # Add back synced_to_sheets column to form_response table if table exists
    if 'form_response' in inspector.get_table_names():
        op.add_column('form_response', sa.Column('synced_to_sheets', sa.Boolean(), nullable=False, server_default=sa.text('false')))

