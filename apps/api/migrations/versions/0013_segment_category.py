"""time without a role: a segment has either a role or a category

Revision ID: 0013
Revises: 0012
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0013'
down_revision: str | None = '0012'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('segments', sa.Column('category', sa.String(length=16), nullable=True))
    op.alter_column('segments', 'role_id', existing_type=sa.Integer(), nullable=True)
    op.create_check_constraint(
        op.f('ck_segments_role_or_category'), 'segments', '(role_id IS NULL) <> (category IS NULL)'
    )


def downgrade() -> None:
    # Если записи без роли уже есть, остановится на NOT NULL и ничего не изменит: молча их не стираем
    op.alter_column('segments', 'role_id', existing_type=sa.Integer(), nullable=False)
    op.drop_constraint(op.f('ck_segments_role_or_category'), 'segments', type_='check')
    op.drop_column('segments', 'category')
