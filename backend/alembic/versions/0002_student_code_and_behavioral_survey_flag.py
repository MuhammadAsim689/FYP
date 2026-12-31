"""student code and behavioral survey flag

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-03 20:42:52.341412

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('student_profiles', schema=None) as batch_op:
        batch_op.add_column(sa.Column('student_code', sa.String(length=30), nullable=True))
        batch_op.add_column(
            sa.Column('has_completed_behavioral_survey', sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch_op.create_unique_constraint('uq_student_code', ['student_code'])

    # --- data fixes for rows that already exist ---
    # Give every existing student a Student ID.
    op.execute(
        "UPDATE student_profiles SET student_code = 'STU-' || substr('0000' || user_id, -4, 4) "
        "WHERE student_code IS NULL"
    )
    # Students who already have survey answers on file count as having completed it.
    op.execute(
        "UPDATE student_profiles SET has_completed_behavioral_survey = " + ("1" if op.get_bind().dialect.name == "sqlite" else "TRUE")
        + " WHERE study_hours_per_day IS NOT NULL"
    )
    # Bring old values inside the new survey limits (study 0-8, sleep 3-12, social 0-12).
    op.execute("UPDATE student_profiles SET study_hours_per_day = 8 WHERE study_hours_per_day > 8")
    op.execute("UPDATE student_profiles SET sleep_hours = 3 WHERE sleep_hours < 3")
    op.execute("UPDATE student_profiles SET sleep_hours = 12 WHERE sleep_hours > 12")
    op.execute("UPDATE student_profiles SET social_media_hours = 12 WHERE social_media_hours > 12")


def downgrade() -> None:
    with op.batch_alter_table('student_profiles', schema=None) as batch_op:
        batch_op.drop_constraint('uq_student_code', type_='unique')
        batch_op.drop_column('has_completed_behavioral_survey')
        batch_op.drop_column('student_code')
