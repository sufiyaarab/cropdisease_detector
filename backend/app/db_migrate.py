"""Applies db/migrations/*.sql that haven't been applied yet (used at start-up and by scripts/migrate.py)."""
import logging
from pathlib import Path

from psycopg.rows import tuple_row

log = logging.getLogger("uvicorn.error")
MIGRATIONS = Path(__file__).resolve().parents[2] / "db" / "migrations"
SKIP = {"001_init.sql"}  # draft written for Supabase Auth; superseded by 002


def pending_migrations(conn) -> list[Path]:
    conn.execute("create schema if not exists app")
    conn.execute("create table if not exists app.schema_migrations "
                 "(name text primary key, applied_at timestamptz not null default now())")
    with conn.cursor(row_factory=tuple_row) as cur:  # works whatever row factory the connection uses
        done = {name for (name,) in cur.execute("select name from app.schema_migrations").fetchall()}
    return [p for p in sorted(MIGRATIONS.glob("*.sql")) if p.name not in SKIP and p.name not in done]


def migrate(conn) -> list[str]:
    """conn: a psycopg connection in autocommit mode. Each file runs in its own transaction.
    An advisory lock stops two servers starting at once from applying the same file twice."""
    if not MIGRATIONS.is_dir():
        log.warning("No migrations folder at %s; skipping automatic migration.", MIGRATIONS)
        return []
    applied = []
    conn.execute("select pg_advisory_lock(727274)")
    try:
        for path in pending_migrations(conn):
            with conn.transaction():
                conn.execute(path.read_text())
                conn.execute("insert into app.schema_migrations (name) values (%s)", (path.name,))
            log.info("Applied database migration %s", path.name)
            applied.append(path.name)
    finally:
        conn.execute("select pg_advisory_unlock(727274)")
    return applied
