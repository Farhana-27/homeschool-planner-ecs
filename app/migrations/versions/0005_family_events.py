"""Private family events

family_id is empty for an event the whole group can see. If it is filled in, only that
family can see the event.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-23
"""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE events
        ADD COLUMN family_id INTEGER REFERENCES families(id) ON DELETE CASCADE
    """)
    op.execute("CREATE INDEX events_family_id_idx ON events (family_id)")


def downgrade():
    # Deliberately does nothing, so a downgrade can never delete the planner's data
    pass
