"""user language

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0005'
down_revision: str | None = '0004'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # До этой версии приложение было только на русском: кто уже есть, тот на русском и остаётся.
    op.add_column('users', sa.Column('language', sa.Enum('en', 'ru', 'it', name='language', native_enum=False, length=16), server_default='ru', nullable=False))
    # Новые люди по умолчанию на английском.
    op.alter_column('users', 'language', server_default='en')


def downgrade() -> None:
    op.drop_column('users', 'language')
