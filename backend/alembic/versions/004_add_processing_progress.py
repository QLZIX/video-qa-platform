"""Add processing progress fields

Revision ID: 004
Revises: 003
Create Date: 2025-10-04

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None


def upgrade():
    # Add processing_step and processing_progress columns
    op.add_column('videos', sa.Column('processing_step', sa.String(50), nullable=True))
    op.add_column('videos', sa.Column('processing_progress', sa.Integer(), nullable=True, server_default='0'))


def downgrade():
    # Remove processing_step and processing_progress columns
    op.drop_column('videos', 'processing_progress')
    op.drop_column('videos', 'processing_step')
