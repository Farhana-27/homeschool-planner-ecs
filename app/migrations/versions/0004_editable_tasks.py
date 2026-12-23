"""Editable children and tasks

Children get a colour of their own instead of one linked to their name. A task now either
repeats every week on one or more days, or happens once on a date. Before this, a weekly
task had a separate row for each day, so matching rows are joined into one.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-23
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE children ADD COLUMN colour TEXT NOT NULL DEFAULT 'purple'
        CHECK (colour IN ('purple', 'blue', 'green', 'orange', 'pink', 'teal'))
    """)
    op.execute("""
        UPDATE children SET colour = CASE lower(name)
            WHEN 'adam' THEN 'blue'
            WHEN 'yusuf' THEN 'green'
            WHEN 'musa' THEN 'orange'
            ELSE 'purple'
        END
    """)

    # days uses 0 for Monday to 6 for Sunday
    op.execute("ALTER TABLE tasks ADD COLUMN days SMALLINT[], ADD COLUMN once_on DATE")

    # Join matching weekly tasks into the oldest one, bringing their ticks with them
    op.execute("""
        CREATE TEMPORARY TABLE joined ON COMMIT DROP AS
        SELECT id, day_of_week,
               min(id) OVER (PARTITION BY child_id, subject, title) AS keep_id
        FROM tasks
    """)
    op.execute("""
        INSERT INTO completions (task_id, done_on)
        SELECT j.keep_id, c.done_on FROM completions c JOIN joined j ON j.id = c.task_id
        ON CONFLICT DO NOTHING
    """)
    op.execute("""
        UPDATE tasks t SET days = j.days
        FROM (
            SELECT keep_id, array_agg(DISTINCT day_of_week ORDER BY day_of_week) AS days
            FROM joined GROUP BY keep_id
        ) j
        WHERE t.id = j.keep_id
    """)
    op.execute("DELETE FROM tasks WHERE days IS NULL")

    op.execute("ALTER TABLE tasks DROP COLUMN day_of_week")
    op.execute("""
        ALTER TABLE tasks
        ADD CONSTRAINT tasks_weekly_or_once CHECK (num_nonnulls(days, once_on) = 1),
        ADD CONSTRAINT tasks_days_valid CHECK (
            days IS NULL
            OR (cardinality(days) > 0 AND days <@ ARRAY[0, 1, 2, 3, 4, 5, 6]::SMALLINT[])
        )
    """)
    op.execute("CREATE INDEX tasks_child_id_idx ON tasks (child_id)")


def downgrade():
    # Deliberately does nothing, so a downgrade can never delete the planner's data
    pass
