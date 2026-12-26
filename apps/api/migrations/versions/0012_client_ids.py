"""client ids: safe retries for entries made offline

Revision ID: 0012
Revises: 0011
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0012'
down_revision: str | None = '0011'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ('roles', 'segments', 'highlights')


def upgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column('client_id', sa.Uuid(), nullable=True))
        op.create_unique_constraint(op.f(f'uq_{table}_client_id'), table, ['client_id'])


def downgrade() -> None:
    for table in TABLES:
        op.drop_constraint(op.f(f'uq_{table}_client_id'), table, type_='unique')
        op.drop_column(table, 'client_id')
