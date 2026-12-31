"""three roles only, prediction stage, alerts table

* removes the Parent role: parent accounts are deleted, student_profiles.parent_id is dropped and the
  users.role check constraint only allows admin / teacher / student
* predictions.stage records which evaluation stage (1 pre-semester, 2 mid-quarter, 3 post-midterm) was used
* alerts: teacher notification history (alert_id, user_id, message, is_read, created_at)

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-04 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- 1. remove the Parent role --------------------------------------------------------------
    op.execute("UPDATE student_profiles SET parent_id = NULL")
    op.execute("DELETE FROM users WHERE role = 'parent'")

    with op.batch_alter_table('student_profiles', schema=None) as batch_op:
        batch_op.drop_index('ix_student_profiles_parent_id')
        batch_op.drop_column('parent_id')

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_constraint('ck_users_role', type_='check')
        batch_op.create_check_constraint('ck_users_role', "role IN ('admin','teacher','student')")

    # --- 2. which stage produced a stored prediction ---------------------------------------------
    with op.batch_alter_table('predictions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('stage', sa.Integer(), nullable=True))

    # --- 3. notification history -----------------------------------------------------------------
    op.create_table(
        'alerts',
        sa.Column('alert_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('message', sa.String(length=500), nullable=False),
        sa.Column('is_read', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('alert_id'),
    )
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_alerts_user_id'), ['user_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_alerts_user_id'))
    op.drop_table('alerts')

    with op.batch_alter_table('predictions', schema=None) as batch_op:
        batch_op.drop_column('stage')

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_constraint('ck_users_role', type_='check')
        batch_op.create_check_constraint('ck_users_role', "role IN ('admin','teacher','student','parent')")

    with op.batch_alter_table('student_profiles', schema=None) as batch_op:
        batch_op.add_column(sa.Column('parent_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_student_profiles_parent_id', 'users', ['parent_id'], ['id'], ondelete='SET NULL')
        batch_op.create_index('ix_student_profiles_parent_id', ['parent_id'], unique=False)
