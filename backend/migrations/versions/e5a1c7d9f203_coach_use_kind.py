"""coach_uses.kind: separate daily limits for AI feedback and AI drafts

Revision ID: e5a1c7d9f203
Revises: d2f7b9c4e815
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = 'e5a1c7d9f203'
down_revision = 'd2f7b9c4e815'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('coach_uses', sa.Column('kind', sa.String(length=10), nullable=False, server_default='feedback'))


def downgrade():
    op.drop_column('coach_uses', 'kind')
