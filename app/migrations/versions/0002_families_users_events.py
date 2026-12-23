"""Families, users and events

A family can have more than one user, so both parents can log in with their own email
and see the same children. Children that already exist are moved into a "Demo family".

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-23
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE families (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    # cognito_sub is Cognito's ID for the user. It is empty until they first log in.
    op.execute("""
        CREATE TABLE users (
            id SERIAL PRIMARY KEY,
            family_id INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
            email TEXT NOT NULL UNIQUE CHECK (email = lower(email)),
            display_name TEXT NOT NULL,
            cognito_sub TEXT UNIQUE,
            is_organiser BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX users_family_id_idx ON users (family_id)")

    # Add the column, fill it in for existing children, then make it required
    op.execute("""
        ALTER TABLE children
        ADD COLUMN family_id INTEGER REFERENCES families(id) ON DELETE CASCADE
    """)
    op.execute("""
        INSERT INTO families (name)
        SELECT 'Demo family' WHERE EXISTS (SELECT 1 FROM children)
    """)
    op.execute("UPDATE children SET family_id = (SELECT id FROM families LIMIT 1)")
    op.execute("ALTER TABLE children ALTER COLUMN family_id SET NOT NULL")
    op.execute("CREATE INDEX children_family_id_idx ON children (family_id)")

    # Events are shared with the whole group. No start_time means an all-day event.
    op.execute("""
        CREATE TABLE events (
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            location TEXT NOT NULL DEFAULT '',
            starts_on DATE NOT NULL,
            ends_on DATE NOT NULL,
            start_time TIME,
            end_time TIME,
            created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CHECK (ends_on >= starts_on),
            CHECK (end_time IS NULL OR start_time IS NOT NULL),
            CHECK (ends_on > starts_on OR end_time IS NULL OR end_time >= start_time)
        )
    """)
    op.execute("CREATE INDEX events_starts_on_idx ON events (starts_on)")


def downgrade():
    # Deliberately does nothing, so a downgrade can never delete the planner's data
    pass
