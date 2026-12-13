import os
from pathlib import Path
from uuid import UUID
import psycopg
from psycopg.rows import dict_row

REPLAY = UUID("0a000000-0000-4000-8000-000000000001")


def db():
    return psycopg.connect(
        os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5
    )


def migrate():
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(3487101)")
        c.execute(
            "CREATE TABLE IF NOT EXISTS migrations (name text PRIMARY KEY, applied timestamptz DEFAULT now())"
        )
        for file in sorted(Path("migrations").glob("*.sql")):
            if not c.execute(
                "SELECT 1 FROM migrations WHERE name=%s", (file.name,)
            ).fetchone():
                c.execute(file.read_text())
                c.execute("INSERT INTO migrations(name) VALUES(%s)", (file.name,))
