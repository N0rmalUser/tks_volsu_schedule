"""user last seen

Revision ID: 5e3f4a6b7c81
Revises: 4d2e3f5a6b70
Create Date: 2026-12-07 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '5e3f4a6b7c81'
down_revision: Union[str, Sequence[str], None] = '4d2e3f5a6b70'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('users', sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True))
    op.create_index(op.f('ix_users_last_seen_at'), 'users', ['last_seen_at'], unique=False)
    # Заполняется по логам, которые ещё хранятся: последнее сообщение или нажатие кнопки.
    # В users платформа хранится именем enum (TELEGRAM), в логах — значением (telegram).
    op.execute("""
        UPDATE users SET last_seen_at = seen.ts
        FROM (
            SELECT platform, user_id, max(ts) AS ts
            FROM logs
            WHERE event = 'bot.update' AND data->>'kind' IN ('message', 'callback')
                AND platform IS NOT NULL AND user_id IS NOT NULL
            GROUP BY platform, user_id
        ) AS seen
        WHERE lower(users.platform) = seen.platform AND users.platform_user_id = seen.user_id
    """)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_users_last_seen_at'), table_name='users')
    op.drop_column('users', 'last_seen_at')
