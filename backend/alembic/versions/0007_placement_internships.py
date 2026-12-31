"""placement: internship opportunities and applications

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-29 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'internship_opportunities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=150), nullable=False),
        sa.Column('company', sa.String(length=150), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('location', sa.String(length=120), nullable=True),
        sa.Column('work_mode', sa.String(length=10), nullable=False),
        sa.Column('duration', sa.String(length=60), nullable=True),
        sa.Column('stipend', sa.String(length=60), nullable=True),
        sa.Column('deadline', sa.Date(), nullable=False),
        sa.Column('is_open', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('min_cgpa', sa.Float(), nullable=True),
        sa.Column('max_backlogs', sa.Integer(), nullable=True),
        sa.Column('min_semester', sa.Integer(), nullable=True),
        sa.Column('departments', sa.JSON(), nullable=False),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("work_mode IN ('onsite','remote','hybrid')", name='ck_internship_work_mode'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        'internship_applications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('opportunity_id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('cover_note', sa.String(length=2000), nullable=True),
        sa.Column('resume_url', sa.String(length=500), nullable=True),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('admin_remarks', sa.String(length=1000), nullable=True),
        sa.Column('applied_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending','shortlisted','accepted','rejected')",
                           name='ck_internship_application_status'),
        sa.ForeignKeyConstraint(['opportunity_id'], ['internship_opportunities.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('opportunity_id', 'student_id', name='uq_internship_application'),
    )
    with op.batch_alter_table('internship_applications', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_internship_applications_opportunity_id'), ['opportunity_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_internship_applications_student_id'), ['student_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('internship_applications', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_internship_applications_student_id'))
        batch_op.drop_index(batch_op.f('ix_internship_applications_opportunity_id'))
    op.drop_table('internship_applications')
    op.drop_table('internship_opportunities')
