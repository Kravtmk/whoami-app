"""sleep category

Revision ID: 0006
Revises: 0005
"""

from collections.abc import Sequence

from alembic import op


revision: str = '0006'
down_revision: str | None = '0005'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Роль «Сон» создавалась сама в категории «Тело». Меняется только категория, время не трогаем.
    # Если человек сам перенёс её в другую категорию, оставляем его выбор.
    op.execute(
        "UPDATE roles SET category = 'sleep' "
        "WHERE category = 'body' AND name IN ('Sleep', 'Сон', 'Sonno')"
    )


def downgrade() -> None:
    op.execute("UPDATE roles SET category = 'body' WHERE category = 'sleep'")
