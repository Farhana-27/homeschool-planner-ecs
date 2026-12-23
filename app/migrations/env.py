from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

import db

load_dotenv()

# SQLAlchemy is only used to run migrations. The app itself uses psycopg directly.
engine = create_engine("postgresql+psycopg://", creator=db.get_migration_connection)

with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        # Two gunicorn workers start together, so make the second one wait for the first
        connection.execute(text("SELECT pg_advisory_xact_lock(1)"))
        context.run_migrations()
