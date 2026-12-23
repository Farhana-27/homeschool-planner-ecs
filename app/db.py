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
    ("Marwa", "Year 3", "plum"),
    ("Adam", "Year 1", "rose"),
    ("Yusuf", "Reception", "apricot"),
    ("Musa", "Nursery", "midnight"),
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
    for name, year_group, colour in DEMO_CHILDREN:
        child = conn.execute(
            "INSERT INTO children (family_id, name, year_group, colour)"
            " VALUES (%s, %s, %s, %s) RETURNING id",
            (family["id"], name, year_group, colour),
        ).fetchone()
        # Collect the days for each task, so a weekly task is saved once
        days = {}
        for day_name, day_tasks in DEMO_TASKS[name].items():
            for task in day_tasks:
                days.setdefault(task, []).append(DAY_NUMBERS[day_name])
        for (subject, title), day_numbers in days.items():
            conn.execute(
                "INSERT INTO tasks (child_id, subject, title, days) VALUES (%s, %s, %s, %s)",
                (child["id"], subject, title, day_numbers),
            )


def get_children(family_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, year_group, colour FROM children WHERE family_id = %s ORDER BY id",
            (family_id,),
        ).fetchall()


def get_child(family_id, child_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, year_group, colour FROM children WHERE id = %s AND family_id = %s",
            (child_id, family_id),
        ).fetchone()


def get_tasks_for_day(family_id, on_date):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT t.id, t.child_id, t.subject, t.title,
                   (c.task_id IS NOT NULL) AS done
            FROM tasks t
            JOIN children ch ON ch.id = t.child_id AND ch.family_id = %(family_id)s
            LEFT JOIN completions c ON c.task_id = t.id AND c.done_on = %(on_date)s
            WHERE t.once_on = %(on_date)s OR %(day)s = ANY(t.days)
            ORDER BY t.child_id, t.id
            """,
            {"family_id": family_id, "on_date": on_date, "day": on_date.weekday()},
        ).fetchall()


def get_week_for_child(child_id, week_start):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT t.id, t.subject, t.title, %(start)s::date + d.day AS on_date,
                   (c.task_id IS NOT NULL) AS done
            FROM generate_series(0, 6) AS d(day)
            JOIN tasks t ON t.once_on = %(start)s::date + d.day OR d.day = ANY(t.days)
            LEFT JOIN completions c
              ON c.task_id = t.id AND c.done_on = %(start)s::date + d.day
            WHERE t.child_id = %(child_id)s
            ORDER BY d.day, t.id
            """,
            {"start": week_start, "child_id": child_id},
        ).fetchall()


def toggle_task(family_id, task_id, on_date):
    """Tick or untick a task. Returns None if this family has no such task on that date."""
    with get_connection() as conn:
        planned = conn.execute(
            """
            SELECT 1 FROM tasks t
            JOIN children ch ON ch.id = t.child_id
            WHERE t.id = %s AND ch.family_id = %s AND (t.once_on = %s OR %s = ANY(t.days))
            """,
            (task_id, family_id, on_date, on_date.weekday()),
        ).fetchone()
        if planned is None:
            return None
        removed = conn.execute(
            "DELETE FROM completions WHERE task_id = %s AND done_on = %s RETURNING task_id",
            (task_id, on_date),
        ).fetchone()
        if removed is not None:
            return "unticked"
        conn.execute(
            "INSERT INTO completions (task_id, done_on) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (task_id, on_date),
        )
        return "ticked"


# Editing. Each of these checks the family, and returns None or False if it doesn't match.

def add_child(family_id, child):
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO children (family_id, name, year_group, colour)"
            " VALUES (%s, %s, %s, %s) RETURNING id",
            (family_id, child["name"], child["year_group"], child["colour"]),
        ).fetchone()["id"]


def update_child(family_id, child_id, child):
    with get_connection() as conn:
        return conn.execute(
            "UPDATE children SET name = %s, year_group = %s, colour = %s"
            " WHERE id = %s AND family_id = %s",
            (child["name"], child["year_group"], child["colour"], child_id, family_id),
        ).rowcount == 1


def delete_child(family_id, child_id):
    with get_connection() as conn:
        return conn.execute(
            "DELETE FROM children WHERE id = %s AND family_id = %s", (child_id, family_id)
        ).rowcount == 1


def get_subjects(family_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT t.subject FROM tasks t JOIN children ch ON ch.id = t.child_id"
            " WHERE ch.family_id = %s ORDER BY t.subject",
            (family_id,),
        ).fetchall()
        return [row["subject"] for row in rows]


def get_task(family_id, task_id):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT t.id, t.child_id, t.subject, t.title, t.days, t.once_on
            FROM tasks t JOIN children ch ON ch.id = t.child_id
            WHERE t.id = %s AND ch.family_id = %s
            """,
            (task_id, family_id),
        ).fetchone()


def add_task(family_id, task):
    with get_connection() as conn:
        return conn.execute(
            """
            INSERT INTO tasks (child_id, subject, title, days, once_on)
            SELECT id, %(subject)s, %(title)s, %(days)s::smallint[], %(once_on)s::date
            FROM children WHERE id = %(child_id)s AND family_id = %(family_id)s
            """,
            {**task, "family_id": family_id},
        ).rowcount == 1


def update_task(family_id, task_id, task):
    # Both the task and the child it is being given to must belong to the family
    with get_connection() as conn:
        return conn.execute(
            """
            UPDATE tasks t
            SET child_id = new.id, subject = %(subject)s, title = %(title)s,
                days = %(days)s::smallint[], once_on = %(once_on)s::date
            FROM children old, children new
            WHERE t.id = %(task_id)s
              AND old.id = t.child_id AND old.family_id = %(family_id)s
              AND new.id = %(child_id)s AND new.family_id = %(family_id)s
            """,
            {**task, "task_id": task_id, "family_id": family_id},
        ).rowcount == 1


def delete_task(family_id, task_id):
    with get_connection() as conn:
        return conn.execute(
            "DELETE FROM tasks t USING children ch"
            " WHERE t.id = %s AND ch.id = t.child_id AND ch.family_id = %s",
            (task_id, family_id),
        ).rowcount == 1


# Calendar. An event with no family can be seen by everyone who is logged in.

def get_events(family_id, first, last):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, title, location, starts_on, ends_on, start_time, end_time, family_id
            FROM events
            WHERE starts_on <= %s AND ends_on >= %s AND (family_id IS NULL OR family_id = %s)
            ORDER BY starts_on, start_time NULLS FIRST, id
            """,
            (last, first, family_id),
        ).fetchall()


def get_event(family_id, event_id):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT e.*, u.display_name AS added_by
            FROM events e LEFT JOIN users u ON u.id = e.created_by
            WHERE e.id = %s AND (e.family_id IS NULL OR e.family_id = %s)
            """,
            (event_id, family_id),
        ).fetchone()


def add_event(user_id, event):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO events (title, description, location, starts_on, ends_on,
                                start_time, end_time, family_id, created_by)
            VALUES (%(title)s, %(description)s, %(location)s, %(starts_on)s, %(ends_on)s,
                    %(start_time)s, %(end_time)s, %(family_id)s, %(user_id)s)
            """,
            {**event, "user_id": user_id},
        )


def update_event(event):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE events
            SET title = %(title)s, description = %(description)s, location = %(location)s,
                starts_on = %(starts_on)s, ends_on = %(ends_on)s, start_time = %(start_time)s,
                end_time = %(end_time)s, family_id = %(family_id)s, updated_at = now()
            WHERE id = %(id)s
            """,
            event,
        )


def delete_event(event_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM events WHERE id = %s", (event_id,))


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
