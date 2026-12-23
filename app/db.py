import os
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from psycopg.rows import dict_row

ALEMBIC_INI = Path(__file__).parent / "alembic.ini"


def connection_settings():
    return {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": os.environ.get("DB_PORT", "5432"),
        "dbname": os.environ.get("DB_NAME", "planner"),
        "user": os.environ.get("DB_USER", "planner"),
        "password": os.environ["DB_PASSWORD"],
    }


def get_connection():
    return psycopg.connect(**connection_settings(), row_factory=dict_row)


def get_migration_connection():
    return psycopg.connect(**connection_settings())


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
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    with get_connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        has_families = conn.execute("SELECT 1 FROM families LIMIT 1").fetchone()
        if has_families is None:
            seed_demo_data(conn)
        add_first_organiser(conn)



DAY_NUMBERS = {"Monday": 0, "Tuesday": 1, "Wednesday": 2, "Thursday": 3,
               "Friday": 4, "Saturday": 5, "Sunday": 6}


def add_first_organiser(conn):
    """Somebody has to be able to log in before anyone can be invited."""
    email = os.environ.get("ORGANISER_EMAIL", "").strip().lower()
    if not email:
        return
    conn.execute(
        """
        INSERT INTO users (family_id, email, display_name, is_organiser)
        SELECT id, %s, 'Organiser', TRUE FROM families ORDER BY id LIMIT 1
        ON CONFLICT (email) DO UPDATE SET is_organiser = TRUE
        """,
        (email,),
    )


def seed_demo_data(conn):
    family = conn.execute(
        "INSERT INTO families (name) VALUES ('Demo family') RETURNING id"
    ).fetchone()
    for name, year_group in DEMO_CHILDREN:
        child = conn.execute(
            "INSERT INTO children (family_id, name, year_group) VALUES (%s, %s, %s) RETURNING id",
            (family["id"], name, year_group),
        ).fetchone()
        for day_name, day_tasks in DEMO_TASKS[name].items():
            for subject, title in day_tasks:
                conn.execute(
                    "INSERT INTO tasks (child_id, day_of_week, subject, title) VALUES (%s, %s, %s, %s)",
                    (child["id"], DAY_NUMBERS[day_name], subject, title),
                )


def get_children(family_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, year_group FROM children WHERE family_id = %s ORDER BY id",
            (family_id,),
        ).fetchall()


def get_child(family_id, child_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, year_group FROM children WHERE id = %s AND family_id = %s",
            (child_id, family_id),
        ).fetchone()


def get_tasks_for_day(family_id, day_of_week, on_date):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT t.id, t.child_id, t.subject, t.title,
                   (c.task_id IS NOT NULL) AS done
            FROM tasks t
            JOIN children ch ON ch.id = t.child_id AND ch.family_id = %s
            LEFT JOIN completions c ON c.task_id = t.id AND c.done_on = %s
            WHERE t.day_of_week = %s
            ORDER BY t.child_id, t.id
            """,
            (family_id, on_date, day_of_week),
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


def toggle_task(family_id, task_id, on_date):
    """Tick or untick a task. Returns False if it isn't one of this family's tasks."""
    with get_connection() as conn:
        owned = conn.execute(
            """
            SELECT 1 FROM tasks t
            JOIN children ch ON ch.id = t.child_id
            WHERE t.id = %s AND ch.family_id = %s
            """,
            (task_id, family_id),
        ).fetchone()
        if owned is None:
            return False
        removed = conn.execute(
            "DELETE FROM completions WHERE task_id = %s AND done_on = %s RETURNING task_id",
            (task_id, on_date),
        ).fetchone()
        if removed is None:
            conn.execute(
                "INSERT INTO completions (task_id, done_on) VALUES (%s, %s)",
                (task_id, on_date),
            )
        return True


def user_exists(email):
    with get_connection() as conn:
        return conn.execute("SELECT 1 FROM users WHERE email = %s", (email,)).fetchone() is not None


def can_request_code(email):
    """Allow five codes per email address every 15 minutes."""
    with get_connection() as conn:
        conn.execute("DELETE FROM login_attempts WHERE created_at < now() - INTERVAL '1 day'")
        conn.execute("DELETE FROM sessions WHERE expires_at < now()")
        recent = conn.execute(
            """
            SELECT count(*) AS total FROM login_attempts
            WHERE email = %s AND created_at > now() - INTERVAL '15 minutes'
            """,
            (email,),
        ).fetchone()
        return recent["total"] < 5


def create_login_attempt(token_hash, email, cognito_session):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO login_attempts (token_hash, email, cognito_session) VALUES (%s, %s, %s)",
            (token_hash, email, cognito_session),
        )


def get_login_attempt(token_hash, minutes):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT token_hash, email, cognito_session FROM login_attempts
            WHERE token_hash = %s AND NOT finished
              AND created_at > now() - make_interval(mins => %s)
            """,
            (token_hash, minutes),
        ).fetchone()


def count_code_try(token_hash):
    with get_connection() as conn:
        row = conn.execute(
            "UPDATE login_attempts SET code_tries = code_tries + 1 WHERE token_hash = %s"
            " RETURNING code_tries",
            (token_hash,),
        ).fetchone()
        return row["code_tries"]


def finish_login_attempt(token_hash):
    # Kept for a day rather than deleted, so it still counts towards the limit on codes
    with get_connection() as conn:
        conn.execute(
            "UPDATE login_attempts SET finished = TRUE, cognito_session = NULL WHERE token_hash = %s",
            (token_hash,),
        )


def create_session(token_hash, email, cognito_sub, days):
    """Log a user in. Returns their ID, or None if they were removed in the meantime."""
    with get_connection() as conn:
        user = conn.execute(
            "UPDATE users SET cognito_sub = %s WHERE email = %s RETURNING id", (cognito_sub, email)
        ).fetchone()
        if user is None:
            return None
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at)"
            " VALUES (%s, %s, now() + make_interval(days => %s))",
            (token_hash, user["id"], days),
        )
        return user["id"]


def get_session_user(token_hash):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT u.id, u.display_name, u.is_organiser, u.family_id, f.name AS family_name
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            JOIN families f ON f.id = u.family_id
            WHERE s.token_hash = %s AND s.expires_at > now()
            """,
            (token_hash,),
        ).fetchone()


def delete_session(token_hash):
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))


def get_people():
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT u.id, u.display_name, u.email, u.is_organiser, f.name AS family_name
            FROM users u JOIN families f ON f.id = u.family_id
            ORDER BY f.name, u.display_name
            """
        ).fetchall()


def get_families():
    with get_connection() as conn:
        return conn.execute("SELECT id, name FROM families ORDER BY name").fetchall()


def add_person(name, email, family_id, new_family, before_saving):
    with get_connection() as conn:
        if new_family:
            family_id = conn.execute(
                "INSERT INTO families (name) VALUES (%s) RETURNING id", (new_family,)
            ).fetchone()["id"]
        conn.execute(
            "INSERT INTO users (family_id, email, display_name) VALUES (%s, %s, %s)",
            (family_id, email, name),
        )
        before_saving(email)


def remove_person(user_id, before_saving):
    with get_connection() as conn:
        person = conn.execute(
            "DELETE FROM users WHERE id = %s RETURNING email", (user_id,)
        ).fetchone()
        if person:
            before_saving(person["email"])
