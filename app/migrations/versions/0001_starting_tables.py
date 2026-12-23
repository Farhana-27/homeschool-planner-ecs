"""Starting tables

The tables the app had before Alembic was added. IF NOT EXISTS means this is safe to
run on a database restored from an older snapshot, which already has them.

Revision ID: 0001
Revises:
Create Date: 2026-12-23
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE IF NOT EXISTS children (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            year_group TEXT NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            child_id INTEGER NOT NULL REFERENCES children(id) ON DELETE CASCADE,
            day_of_week SMALLINT NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
            subject TEXT NOT NULL,
            title TEXT NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE IF NOT EXISTS completions (
            task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            done_on DATE NOT NULL,
            PRIMARY KEY (task_id, done_on)
        )
    """)


def downgrade():
    # Deliberately does nothing, so a downgrade can never delete the planner's data
    pass
