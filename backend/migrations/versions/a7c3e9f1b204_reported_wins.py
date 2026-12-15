"""interactions.won_amount / won_at: what a student says they actually won

Revision ID: a7c3e9f1b204
Revises: e5a1c7d9f203
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = 'a7c3e9f1b204'
down_revision = 'e5a1c7d9f203'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('interactions', sa.Column('won_amount', sa.Numeric(10, 2), nullable=True))
    op.add_column('interactions', sa.Column('won_at', sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column('interactions', 'won_at')
    op.drop_column('interactions', 'won_amount')
