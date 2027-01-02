"""Google Calendar as the plan, start time on segments

Revision ID: 0017
Revises: 0016
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0017'
down_revision: str | None = '0016'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('segments', sa.Column('start_min', sa.Integer(), nullable=True))
    op.create_check_constraint(
        op.f('ck_segments_start_min'), 'segments', 'start_min >= 0 AND start_min + minutes <= 1440'
    )
    op.create_table(
        'calendars',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('secret_url', sa.Text(), nullable=False),
        sa.Column('since', sa.Date(), nullable=False),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('problem', sa.String(length=32), nullable=True),
        sa.ForeignKeyConstraint(
            ['user_id'], ['users.id'], name=op.f('fk_calendars_user_id_users'), ondelete='CASCADE'
        ),
        sa.PrimaryKeyConstraint('user_id', name=op.f('pk_calendars')),
    )
    op.create_table(
        'calendar_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(length=64), nullable=False),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('start_min', sa.Integer(), nullable=False),
        sa.Column('end_min', sa.Integer(), nullable=False),
        sa.Column('skipped', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('segment_id', sa.Integer(), nullable=True),
        sa.CheckConstraint(
            'start_min >= 0 AND start_min < end_min AND end_min <= 1440',
            name=op.f('ck_calendar_events_time'),
        ),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['users.id'],
            name=op.f('fk_calendar_events_user_id_users'),
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['segment_id'],
            ['segments.id'],
            name=op.f('fk_calendar_events_segment_id_segments'),
            ondelete='SET NULL',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_calendar_events')),
        sa.UniqueConstraint('user_id', 'key', name='uq_calendar_events_user_key'),
        sa.UniqueConstraint('segment_id', name=op.f('uq_calendar_events_segment_id')),
    )
    op.create_index('ix_calendar_events_user_day', 'calendar_events', ['user_id', 'day'])


def downgrade() -> None:
    op.drop_table('calendar_events')
    op.drop_table('calendars')
    op.drop_constraint(op.f('ck_segments_start_min'), 'segments', type_='check')
    op.drop_column('segments', 'start_min')
