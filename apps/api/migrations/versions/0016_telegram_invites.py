"""personal Telegram links from the family admin

Revision ID: 0016
Revises: 0015
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0016'
down_revision: str | None = '0015'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        'telegram_link_codes', 'code', type_=sa.String(length=64), existing_type=sa.String(length=8)
    )
    op.add_column(
        'telegram_link_codes',
        sa.Column('invited', sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        'users', sa.Column('bot_player', sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    op.add_column(
        'users', sa.Column('time_reminders', sa.Boolean(), server_default=sa.true(), nullable=False)
    )


def downgrade() -> None:
    op.drop_column('users', 'time_reminders')
    op.drop_column('users', 'bot_player')
    op.drop_column('telegram_link_codes', 'invited')
    op.execute('DELETE FROM telegram_link_codes WHERE length(code) > 8')
    op.alter_column(
        'telegram_link_codes', 'code', type_=sa.String(length=8), existing_type=sa.String(length=64)
    )
