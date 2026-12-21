"""Scout: brag sheets (what Scout knows about a student) and application kits

Revision ID: b2e6d4a8c193
Revises: a7c3e9f1b204
Create Date: 2026-12-20
"""
from alembic import op
import sqlalchemy as sa

revision = 'b2e6d4a8c193'
down_revision = 'a7c3e9f1b204'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'brag_sheets',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_text', sa.Text(), nullable=False, server_default=''),
        sa.Column('headline', sa.String(length=300), nullable=True),
        sa.Column('items', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('questions', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('matches', sa.JSON(), nullable=True),
        sa.Column('matches_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_brag_sheets_user_id', 'brag_sheets', ['user_id'], unique=True)

    op.create_table(
        'application_kits',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('scholarship_id', sa.Integer(), sa.ForeignKey('scholarships.id', ondelete='CASCADE'), nullable=False),
        sa.Column('data', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('user_id', 'scholarship_id', name='uq_kit_user_scholarship'),
    )
    op.create_index('ix_application_kits_user_id', 'application_kits', ['user_id'])
    op.create_index('ix_application_kits_scholarship_id', 'application_kits', ['scholarship_id'])


def downgrade():
    op.drop_index('ix_application_kits_scholarship_id', table_name='application_kits')
    op.drop_index('ix_application_kits_user_id', table_name='application_kits')
    op.drop_table('application_kits')
    op.drop_index('ix_brag_sheets_user_id', table_name='brag_sheets')
    op.drop_table('brag_sheets')
