import os

import psycopg
from psycopg.rows import dict_row


def get_connection():
    return psycopg.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ.get("DB_NAME", "planner"),
        user=os.environ.get("DB_USER", "planner"),
        password=os.environ["DB_PASSWORD"],
        row_factory=dict_row,
    )


SCHEMA = """
CREATE TABLE IF NOT EXISTS children (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    year_group TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id SERIAL PRIMARY KEY,
    child_id INTEGER NOT NULL REFERENCES children(id) ON DELETE CASCADE,
    day_of_week SMALLINT NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    subject TEXT NOT NULL,
    title TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS completions (
    task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    done_on DATE NOT NULL,
    PRIMARY KEY (task_id, done_on)
);
"""
DEMO_CHILDREN = [
    ("Marwa", "Year 3"),
    ("Adam", "Year 1"),
    ("Yusuf", "Reception"),
    ("Musa", "Nursery"),
]

# Marwa (Year 3)
MARWA_DAY_A = [
    ("Maths", "Maths lesson"),
    ("English", "Spelling practice"),
    ("Reading", "Reading Eggs lesson"),
    ("Quran", "Revise previous surahs"),
]
MARWA_DAY_B = [
    ("Reading", "Reading lesson"),
    ("Maths", "Mental Minute"),
    ("Maths", "Mathseeds lesson"),
    ("Quran", "Memorise new surah"),
]

# Adam (Year 1)
ADAM_DAY_A = [
    ("Maths", "Maths lesson"),
    ("English", "Spelling practice"),
    ("Reading", "Reading Eggs lesson"),
    ("Qaidah", "Qaidah lesson"),
]
ADAM_DAY_B = [
    ("Reading", "Reading lesson"),
    ("Maths", "Mental Minute"),
    ("Maths", "Mathseeds lesson"),
    ("Quran", "Memorise and revise"),
]

# Yusuf (Reception)
YUSUF_DAY = [
    ("Qaidah", "Qaidah lesson"),
    ("Reading", "Reading Eggs Junior lesson"),
]

# Musa (Nursery)
MUSA_DAY = [
    ("Reading", "Reading time"),
    ("Play", "Playtime"),
]

SPORT = [("PE", "Sport club")]

DEMO_TASKS = {
    "Marwa": {
        "Monday": MARWA_DAY_A,
        "Tuesday": MARWA_DAY_B,
        "Wednesday": MARWA_DAY_A,
        "Thursday": MARWA_DAY_B,
        "Saturday": MARWA_DAY_A + SPORT,
        "Sunday": MARWA_DAY_B + SPORT,
    },
    "Adam": {
        "Monday": ADAM_DAY_A,
        "Tuesday": ADAM_DAY_B,
        "Wednesday": ADAM_DAY_A,
        "Thursday": ADAM_DAY_B,
        "Saturday": ADAM_DAY_A + SPORT,
        "Sunday": ADAM_DAY_B + SPORT,
    },
    "Yusuf": {
        "Monday": YUSUF_DAY,
        "Tuesday": YUSUF_DAY,
        "Wednesday": YUSUF_DAY,
        "Thursday": YUSUF_DAY,
        "Saturday": SPORT,
        "Sunday": SPORT,
    },
    "Musa": {
        "Monday": MUSA_DAY,
        "Tuesday": MUSA_DAY,
        "Wednesday": MUSA_DAY,
        "Thursday": MUSA_DAY,
        "Saturday": MUSA_DAY,
        "Sunday": MUSA_DAY,
    },
}


def init_db():
    with get_connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        conn.execute(SCHEMA)
        has_children = conn.execute("SELECT 1 FROM children LIMIT 1").fetchone()
        if has_children is None:
            seed_demo_data(conn)



DAY_NUMBERS = {"Monday": 0, "Tuesday": 1, "Wednesday": 2, "Thursday": 3,
               "Friday": 4, "Saturday": 5, "Sunday": 6}


def seed_demo_data(conn):
    for name, year_group in DEMO_CHILDREN:
        child = conn.execute(
            "INSERT INTO children (name, year_group) VALUES (%s, %s) RETURNING id",
            (name, year_group),
        ).fetchone()
        for day_name, day_tasks in DEMO_TASKS[name].items():
            for subject, title in day_tasks:
                conn.execute(
                    "INSERT INTO tasks (child_id, day_of_week, subject, title) VALUES (%s, %s, %s, %s)",
                    (child["id"], DAY_NUMBERS[day_name], subject, title),
                )


def get_children():
    with get_connection() as conn:
        return conn.execute("SELECT id, name, year_group FROM children ORDER BY id").fetchall()


def get_child(child_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, year_group FROM children WHERE id = %s", (child_id,)
        ).fetchone()


def get_tasks_for_day(day_of_week, on_date):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT t.id, t.child_id, t.subject, t.title,
                   (c.task_id IS NOT NULL) AS done
            FROM tasks t
            LEFT JOIN completions c ON c.task_id = t.id AND c.done_on = %s
            WHERE t.day_of_week = %s
            ORDER BY t.child_id, t.id
            """,
            (on_date, day_of_week),
        ).fetchall()


def get_week_for_child(child_id, week_start):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT t.id, t.day_of_week, t.subject, t.title,
                   (c.task_id IS NOT NULL) AS done
            FROM tasks t
            LEFT JOIN completions c
              ON c.task_id = t.id AND c.done_on = %s::date + t.day_of_week
            WHERE t.child_id = %s
            ORDER BY t.day_of_week, t.id
            """,
            (week_start, child_id),
        ).fetchall()


def toggle_task(task_id, on_date):
    with get_connection() as conn:
        removed = conn.execute(
            "DELETE FROM completions WHERE task_id = %s AND done_on = %s RETURNING task_id",
            (task_id, on_date),
        ).fetchone()
        if removed is None:
            conn.execute(
                "INSERT INTO completions (task_id, done_on) VALUES (%s, %s)",
                (task_id, on_date),
            )
