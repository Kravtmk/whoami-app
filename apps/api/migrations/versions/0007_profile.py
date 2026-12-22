"""profile: figure and skills visibility

Revision ID: 0007
Revises: 0006
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0007'
down_revision: str | None = '0006'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('users', sa.Column('figure', sa.Enum('shadow', 'samurai', name='figure', native_enum=False, length=16), server_default='shadow', nullable=False))
    # У всех, кто уже есть, навыки закрыты, пока человек сам их не откроет.
    op.add_column('users', sa.Column('skills_shared', sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.drop_column('users', 'skills_shared')
    op.drop_column('users', 'figure')
