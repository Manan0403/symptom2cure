"""Apply database migrations in order (Plan task P0.2).

    python db/apply.py            # apply every pending db/migrations/NNN_*.sql
    python db/apply.py --status   # list applied / pending, change nothing

Connection string: env var SUPABASE_DB_URL, or a line SUPABASE_DB_URL=... in the repo's .env
file (never commit .env). For Supabase use the *Session pooler* string from
Project → Connect, e.g. postgresql://postgres.<ref>:<password>@aws-1-ap-south-1.pooler.supabase.com:5432/postgres

Each migration runs in a single transaction and records itself in public.schema_migrations,
so running this twice is harmless. Never edit a migration that has been applied anywhere —
add a new NNN_*.sql file instead.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def read_db_url() -> str:
    url = os.environ.get("SUPABASE_DB_URL", "").strip()
    env_file = REPO_ROOT / ".env"
    if not url and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key.strip() == "SUPABASE_DB_URL":
                url = value.strip().strip('"').strip("'")
    return url


def migration_files():
    return sorted(p for p in MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"))


def applied_versions(cur) -> set:
    cur.execute("SELECT to_regclass('public.schema_migrations')")
    if cur.fetchone()[0] is None:
        return set()
    cur.execute("SELECT version FROM public.schema_migrations")
    return {row[0] for row in cur.fetchall()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", action="store_true", help="show applied/pending migrations only")
    args = ap.parse_args(argv)

    url = read_db_url()
    if not url:
        print("No database URL. Set SUPABASE_DB_URL in your environment or in .env (see .env.example).")
        return 2

    import psycopg2  # in requirements.txt

    conn = psycopg2.connect(url)
    try:
        with conn.cursor() as cur:
            done = applied_versions(cur)
        conn.commit()

        pending = [p for p in migration_files() if p.stem not in done]
        for p in migration_files():
            print(f"  {'applied ' if p.stem in done else 'PENDING '} {p.name}")
        if args.status or not pending:
            print("Nothing to apply." if not pending else f"{len(pending)} pending.")
            return 0

        for path in pending:
            print(f"Applying {path.name} ...", end=" ", flush=True)
            sql = path.read_text(encoding="utf-8")
            try:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    if path.stem not in applied_versions(cur):  # file forgot to record itself
                        cur.execute("INSERT INTO public.schema_migrations (version) VALUES (%s)", (path.stem,))
                conn.commit()
                print("ok")
            except Exception as exc:
                conn.rollback()
                print("FAILED — nothing from this file was applied.")
                print(f"  {exc}")
                return 1
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
