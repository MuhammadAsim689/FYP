"""model selection, evaluation results and prediction feedback

* system_settings: key/value store (holds the admin-selected active model)
* model_evaluations: real evaluation runs (accuracy / precision / recall / F1 / confusion matrix) per model
* prediction_feedback: teachers' verdicts on stored predictions
* predictions.model_key: which model produced a prediction (existing rows were all made by XGBoost)

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-05 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('predictions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('model_key', sa.String(length=30), nullable=True))
    op.execute("UPDATE predictions SET model_key = 'xgboost' WHERE model_key IS NULL")

    op.create_table(
        'system_settings',
        sa.Column('key', sa.String(length=50), nullable=False),
        sa.Column('value', sa.String(length=200), nullable=False),
        sa.Column('updated_by', sa.Integer(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['updated_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('key'),
    )

    op.create_table(
        'model_evaluations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('model_key', sa.String(length=30), nullable=False),
        sa.Column('dataset_name', sa.String(length=200), nullable=False),
        sa.Column('n_samples', sa.Integer(), nullable=False),
        sa.Column('threshold', sa.Float(), nullable=False),
        sa.Column('accuracy', sa.Float(), nullable=False),
        sa.Column('precision', sa.Float(), nullable=False),
        sa.Column('recall', sa.Float(), nullable=False),
        sa.Column('f1', sa.Float(), nullable=False),
        sa.Column('true_negatives', sa.Integer(), nullable=False),
        sa.Column('false_positives', sa.Integer(), nullable=False),
        sa.Column('false_negatives', sa.Integer(), nullable=False),
        sa.Column('true_positives', sa.Integer(), nullable=False),
        sa.Column('evaluated_by', sa.Integer(), nullable=True),
        sa.Column('evaluated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['evaluated_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('model_evaluations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_model_evaluations_model_key'), ['model_key'], unique=False)

    op.create_table(
        'prediction_feedback',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('prediction_id', sa.Integer(), nullable=False),
        sa.Column('teacher_id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('course_id', sa.Integer(), nullable=True),
        sa.Column('model_key', sa.String(length=30), nullable=True),
        sa.Column('verdict', sa.String(length=10), nullable=False),
        sa.Column('observed_outcome', sa.String(length=10), nullable=True),
        sa.Column('comment', sa.String(length=1000), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("verdict IN ('correct','incorrect','other')", name='ck_feedback_verdict'),
        sa.CheckConstraint("observed_outcome IS NULL OR observed_outcome IN ('at_risk','on_track')",
                           name='ck_feedback_outcome'),
        sa.ForeignKeyConstraint(['prediction_id'], ['predictions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['teacher_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['course_id'], ['courses.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('prediction_id', 'teacher_id', name='uq_feedback_prediction_teacher'),
    )
    with op.batch_alter_table('prediction_feedback', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_prediction_feedback_prediction_id'), ['prediction_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_prediction_feedback_teacher_id'), ['teacher_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_prediction_feedback_student_id'), ['student_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_prediction_feedback_model_key'), ['model_key'], unique=False)


def downgrade() -> None:
    op.drop_table('prediction_feedback')
    op.drop_table('model_evaluations')
    op.drop_table('system_settings')
    with op.batch_alter_table('predictions', schema=None) as batch_op:
        batch_op.drop_column('model_key')
