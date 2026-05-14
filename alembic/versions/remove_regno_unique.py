"""remove regno unique constraint

Revision ID: remove_regno_unique
Revises: 0e903528438f
Create Date: 2024-01-09 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'remove_regno_unique'
down_revision = '0e903528438f'  # Point to the other head
branch_labels = None
depends_on = None

def upgrade() -> None:
    # Add email_id column to related tables
    op.add_column('proshow_attendance', sa.Column('user_email_id', sa.String(150), nullable=True))
    op.add_column('registration', sa.Column('user_email_id', sa.String(150), nullable=True))
    
    # Update the new columns with data from users table
    op.execute("""
        UPDATE proshow_attendance pa
        SET user_email_id = u.email_id
        FROM users u
        WHERE pa.reg_no = u.reg_no;
        
        UPDATE registration r
        SET user_email_id = u.email_id
        FROM users u
        WHERE r.reg_no = u.reg_no;
    """)
    
    # Drop existing foreign key constraints
    op.drop_constraint('proshow_attendance_reg_no_fkey', 'proshow_attendance', type_='foreignkey')
    op.drop_constraint('registration_reg_no_fkey', 'registration', type_='foreignkey')
    
    # Drop the unique constraint on reg_no
    op.drop_constraint('users_reg_no_key', 'users', type_='unique')
    
    # Create new foreign keys using email_id
    op.create_foreign_key('proshow_attendance_user_fkey', 'proshow_attendance', 'users', ['user_email_id'], ['email_id'])
    op.create_foreign_key('registration_user_fkey', 'registration', 'users', ['user_email_id'], ['email_id'])

def downgrade() -> None:
    # Drop new foreign keys
    op.drop_constraint('proshow_attendance_user_fkey', 'proshow_attendance', type_='foreignkey')
    op.drop_constraint('registration_user_fkey', 'registration', type_='foreignkey')
    
    # Recreate unique constraint
    op.create_unique_constraint('users_reg_no_key', 'users', ['reg_no'])
    
    # Recreate old foreign keys
    op.create_foreign_key('proshow_attendance_reg_no_fkey', 'proshow_attendance', 'users', ['reg_no'], ['reg_no'])
    op.create_foreign_key('registration_reg_no_fkey', 'registration', 'users', ['reg_no'], ['reg_no'])
    
    # Drop added columns
    op.drop_column('proshow_attendance', 'user_email_id')
    op.drop_column('registration', 'user_email_id')
