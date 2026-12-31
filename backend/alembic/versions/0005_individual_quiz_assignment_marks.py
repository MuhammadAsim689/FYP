"""individual quiz and assignment marks

Teachers now enter each quiz / assignment mark; the server stores the list and derives the average the model uses.
Existing rows keep their averages (the lists stay NULL).

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-06 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('assessments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('quiz_marks', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('assignment_marks', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('assessments', schema=None) as batch_op:
        batch_op.drop_column('assignment_marks')
        batch_op.drop_column('quiz_marks')
