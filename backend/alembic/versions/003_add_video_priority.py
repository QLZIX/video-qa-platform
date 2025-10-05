"""add video priority and preload fields

Revision ID: 003
Revises: 002
Create Date: 2025-10-03

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade():
    # Add priority column
    op.add_column('videos', sa.Column('priority', sa.String(length=10), nullable=True))
    op.create_index('ix_videos_priority', 'videos', ['priority'])
    op.execute("UPDATE videos SET priority = 'medium' WHERE priority IS NULL")

    # Add is_preloaded column
    op.add_column('videos', sa.Column('is_preloaded', sa.String(length=10), nullable=True))
    op.execute("UPDATE videos SET is_preloaded = 'false' WHERE is_preloaded IS NULL")


def downgrade():
    op.drop_index('ix_videos_priority', table_name='videos')
    op.drop_column('videos', 'priority')
    op.drop_column('videos', 'is_preloaded')
