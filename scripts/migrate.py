"""Applies the database migrations in db/migrations that haven't been applied yet, in order.

From the backend folder (with its virtual environment active):

    python ../scripts/migrate.py            # apply (reads DATABASE_URL from backend/.env)
    python ../scripts/migrate.py --status   # list pending migrations

The backend also does this by itself at start-up (AUTO_MIGRATE=true), so this script is
only needed to migrate by hand. Running it twice is safe. 001_init.sql is the old
Supabase Auth draft and is skipped.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import psycopg  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from app.db_migrate import migrate, pending_migrations  # noqa: E402


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / "backend" / ".env")
    url = os.getenv("DATABASE_URL")
    if not url:
        sys.exit("Set DATABASE_URL first (Supabase: Connect > Session pooler).")
    with psycopg.connect(url, autocommit=True) as conn:
        if "--status" in sys.argv:
            pending = pending_migrations(conn)
            print("\n".join(f"pending  {p.name}" for p in pending) or "Nothing pending.")
            return
        applied = migrate(conn)
        print("\n".join(f"applied {name}" for name in applied) or "Database is up to date.")


if __name__ == "__main__":
    main()
