"""logs, heartbeats, daily metrics

Revision ID: 4d2e3f5a6b70
Revises: 3b1c2d4e5f60
Create Date: 2026-12-06 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '4d2e3f5a6b70'
down_revision: Union[str, Sequence[str], None] = '3b1c2d4e5f60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('logs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('ts', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('service', sa.String(length=20), nullable=False),
    sa.Column('level', sa.String(length=10), nullable=False),
    sa.Column('event', sa.String(length=100), nullable=False),
    sa.Column('platform', sa.String(length=10), nullable=True),
    sa.Column('user_id', sa.BigInteger(), nullable=True),
    sa.Column('data', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_logs'))
    )
    op.create_index('ix_logs_ts', 'logs', ['ts'], unique=False)
    op.create_index('ix_logs_event_ts', 'logs', ['event', 'ts'], unique=False)
    op.create_index('ix_logs_user', 'logs', ['platform', 'user_id', 'ts'], unique=False)
    op.create_table('heartbeats',
    sa.Column('service', sa.String(length=20), nullable=False),
    sa.Column('minute', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('service', 'minute', name=op.f('pk_heartbeats'))
    )
    op.create_table('daily_metrics',
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('metric', sa.String(length=30), nullable=False),
    sa.Column('key', sa.String(length=30), nullable=False),
    sa.Column('value', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('day', 'metric', 'key', name=op.f('pk_daily_metrics'))
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('daily_metrics')
    op.drop_table('heartbeats')
    op.drop_index('ix_logs_user', table_name='logs')
    op.drop_index('ix_logs_event_ts', table_name='logs')
    op.drop_index('ix_logs_ts', table_name='logs')
    op.drop_table('logs')
