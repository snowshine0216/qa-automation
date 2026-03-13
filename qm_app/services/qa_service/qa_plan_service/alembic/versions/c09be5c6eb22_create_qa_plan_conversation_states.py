"""create_qa_plan_conversation_states

Revision ID: c09be5c6eb22
Revises:
Create Date: 2026-01-22 21:55:45.374551

This migration creates the session management table for QA Plan Service.
It only manages qm_app_qa_plan_* tables and does NOT touch any existing
Django or other application tables.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c09be5c6eb22'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the QA Plan conversation states table."""
    op.create_table(
        'qm_app_qa_plan_conversation_states',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('session_id', sa.String(length=255), nullable=False),
        sa.Column('user_id', sa.String(length=255), nullable=False),
        sa.Column('current_phase', sa.String(length=50), nullable=False),
        sa.Column('materials', sa.JSON(), nullable=True),
        sa.Column('focus_areas', sa.JSON(), nullable=True),
        sa.Column('auto_refinement_count', sa.Integer(), nullable=True, default=0),
        sa.Column('human_refinement_count', sa.Integer(), nullable=True, default=0),
        sa.Column('max_auto_refinements', sa.Integer(), nullable=True, default=2),
        sa.Column('max_human_refinements', sa.Integer(), nullable=True, default=3),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "current_phase IN ('collecting_materials', 'collecting_focus', "
            "'generating', 'evaluating', 'awaiting_approval', 'refining', "
            "'publishing', 'done')",
            name='valid_phase_check'
        ),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create indexes
    op.create_index(
        'idx_conversation_states_expires_at',
        'qm_app_qa_plan_conversation_states',
        ['expires_at'],
        unique=False,
    )
    op.create_index(
        'ix_qm_app_qa_plan_conversation_states_session_id',
        'qm_app_qa_plan_conversation_states',
        ['session_id'],
        unique=True,
    )
    op.create_index(
        'ix_qm_app_qa_plan_conversation_states_user_id',
        'qm_app_qa_plan_conversation_states',
        ['user_id'],
        unique=False,
    )


def downgrade() -> None:
    """Drop the QA Plan conversation states table."""
    op.drop_index(
        'ix_qm_app_qa_plan_conversation_states_user_id',
        table_name='qm_app_qa_plan_conversation_states',
    )
    op.drop_index(
        'ix_qm_app_qa_plan_conversation_states_session_id',
        table_name='qm_app_qa_plan_conversation_states',
    )
    op.drop_index(
        'idx_conversation_states_expires_at',
        table_name='qm_app_qa_plan_conversation_states',
    )
    op.drop_table('qm_app_qa_plan_conversation_states')
