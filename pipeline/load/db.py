"""Shared database helpers for loaders: connection from .env / env var, fast COPY into temp tables."""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path
from typing import Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "db"))
from apply import read_db_url  # noqa: E402  (same .env logic as db/apply.py)


def connect():
    import psycopg2

    url = read_db_url()
    if not url:
        raise SystemExit("No SUPABASE_DB_URL. Copy .env.example to .env and paste the Session pooler string.")
    return psycopg2.connect(url)


def copy_rows(cur, table: str, columns: Sequence[str], rows: Iterable[Sequence]) -> int:
    """COPY rows into `table` (normally a TEMP table). Empty strings become NULL."""
    buf = io.StringIO()
    w = csv.writer(buf)
    n = 0
    for row in rows:
        w.writerow(["" if v is None else v for v in row])
        n += 1
    buf.seek(0)
    cur.copy_expert(
        f"COPY {table} ({', '.join(columns)}) FROM STDIN WITH (FORMAT csv, NULL '')", buf)
    return n
