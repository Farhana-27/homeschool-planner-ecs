"""Login attempts and sessions

login_attempts holds a login between asking for a code and typing it in.
sessions holds who is logged in. Only a hash of each browser's token is stored, so
the tokens can't be read from the database and used to log in.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-23
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    # cognito_session is empty when the email has not been invited, so no code was sent
    op.execute("""
        CREATE TABLE login_attempts (
            token_hash TEXT PRIMARY KEY,
            email TEXT NOT NULL,
            cognito_session TEXT,
            code_tries INTEGER NOT NULL DEFAULT 0,
            finished BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX login_attempts_email_idx ON login_attempts (email, created_at)")
    op.execute("""
        CREATE TABLE sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            expires_at TIMESTAMPTZ NOT NULL
        )
    """)
    op.execute("CREATE INDEX sessions_user_id_idx ON sessions (user_id)")


def downgrade():
    # Deliberately does nothing, so a downgrade can never delete the planner's data
    pass
