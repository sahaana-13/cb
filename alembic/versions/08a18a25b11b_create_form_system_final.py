"""create_form_system_final

Revision ID: 08a18a25b11b
Revises: c77d76a303dc
Create Date: 2025-11-06 01:12:13.227456

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '08a18a25b11b'
down_revision: Union[str, Sequence[str], None] = 'e00cddfb037e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create form system tables - SAFE for production."""
    # Create user_profile table
    op.create_table('user_profile',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('student_name', sa.String(length=100), nullable=False),
        sa.Column('register_number', sa.String(length=20), nullable=False),
        sa.Column('department', sa.String(length=50), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('section', sa.String(length=5), nullable=False),
        sa.Column('email', sa.String(length=100), nullable=False),
        sa.Column('phone_number', sa.String(length=15), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
        sa.UniqueConstraint('register_number')
    )
    op.create_index(op.f('ix_user_profile_id'), 'user_profile', ['id'], unique=False)
    
    # Create form table with is_active
    op.create_table('form',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('event_id', sa.Integer(), nullable=True),
        sa.Column('form_title', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_by', sa.String(length=50), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['event_id'], ['events.event_id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_form_id'), 'form', ['id'], unique=False)
    
    # Create form_field table
    op.create_table('form_field',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('form_id', sa.Integer(), nullable=True),
        sa.Column('field_label', sa.String(length=100), nullable=False),
        sa.Column('field_type', sa.String(length=30), nullable=False),
        sa.Column('is_required', sa.Boolean(), nullable=True),
        sa.Column('options', sa.JSON(), nullable=True),
        sa.Column('is_default', sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(['form_id'], ['form.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_form_field_id'), 'form_field', ['id'], unique=False)
    
    # Create form_response table
    op.create_table('form_response',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('form_id', sa.Integer(), nullable=True),
        sa.Column('user_reg_no', sa.String(length=20), nullable=False),
        sa.Column('user_email', sa.String(length=100), nullable=False),
        sa.Column('user_name', sa.String(length=100), nullable=True),
        sa.Column('responses', sa.JSON(), nullable=False),
        sa.Column('submitted_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['form_id'], ['form.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_form_response_id'), 'form_response', ['id'], unique=False)


def downgrade() -> None:
    """Remove form system tables."""
    op.drop_index(op.f('ix_form_response_id'), table_name='form_response')
    op.drop_table('form_response')
    op.drop_index(op.f('ix_form_field_id'), table_name='form_field')
    op.drop_table('form_field')
    op.drop_index(op.f('ix_form_id'), table_name='form')
    op.drop_table('form')
    op.drop_index(op.f('ix_user_profile_id'), table_name='user_profile')
    op.drop_table('user_profile')
