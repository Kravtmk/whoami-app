"""Several Google Calendars per person

Revision ID: 0018
Revises: 0017
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0018'
down_revision: str | None = '0017'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(op.f('pk_calendars'), 'calendars', type_='primary')
    op.execute('ALTER TABLE calendars ADD COLUMN id SERIAL CONSTRAINT pk_calendars PRIMARY KEY')
    op.create_index(op.f('ix_calendars_user_id'), 'calendars', ['user_id'])
    op.add_column('calendars', sa.Column('name', sa.String(length=100), nullable=True))
    op.add_column('calendars', sa.Column('role_id', sa.Integer(), nullable=True))
    op.add_column('calendars', sa.Column('category', sa.String(length=16), nullable=True))
    op.create_foreign_key(
        op.f('fk_calendars_role_id_roles'),
        'calendars',
        'roles',
        ['role_id'],
        ['id'],
        ondelete='SET NULL',
    )
    op.add_column('calendar_events', sa.Column('calendar_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_calendar_events_calendar_id'), 'calendar_events', ['calendar_id'])
    op.create_foreign_key(
        op.f('fk_calendar_events_calendar_id_calendars'),
        'calendar_events',
        'calendars',
        ['calendar_id'],
        ['id'],
        ondelete='SET NULL',
    )
    # пока у человека был один календарь, все события были из него
    op.execute(
        'UPDATE calendar_events e SET calendar_id = c.id FROM calendars c WHERE c.user_id = e.user_id'
    )


def downgrade() -> None:
    # прежний код знает один календарь: остаётся подключённый первым
    op.execute(
        'DELETE FROM calendars c USING calendars f WHERE f.user_id = c.user_id AND f.id < c.id'
    )
    op.drop_column('calendar_events', 'calendar_id')
    op.drop_index(op.f('ix_calendars_user_id'), table_name='calendars')
    op.drop_column('calendars', 'category')
    op.drop_column('calendars', 'role_id')
    op.drop_column('calendars', 'name')
    op.drop_column('calendars', 'id')
    op.create_primary_key(op.f('pk_calendars'), 'calendars', ['user_id'])
