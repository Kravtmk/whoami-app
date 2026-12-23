"""role ideal: the share of the day a person would like

Revision ID: 0008
Revises: 0007
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0008'
down_revision: str | None = '0007'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('roles', sa.Column('ideal', sa.Integer(), nullable=True))
    op.create_check_constraint(op.f('ck_roles_ideal'), 'roles', 'ideal >= 0 AND ideal <= 100')


def downgrade() -> None:
    op.drop_constraint(op.f('ck_roles_ideal'), 'roles', type_='check')
    op.drop_column('roles', 'ideal')
