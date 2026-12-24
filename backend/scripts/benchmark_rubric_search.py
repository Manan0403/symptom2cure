"""Measure p95 for representative rubric queries against the loaded Kent scope.

Run from the repository root with `python3 -m backend.scripts.benchmark_rubric_search`.
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "db"))

from apply import read_db_url  # noqa: E402
from backend.app.repositories.postgres_repertory import (  # noqa: E402
    RUBRIC_SEARCH_SQL,
    PostgresRepertoryRepository,
)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=5)
    args = parser.parse_args(argv)
    if args.repetitions < 1:
        parser.error("--repetitions must be positive")

    import psycopg2

    db_url = read_db_url()
    if not db_url:
        raise SystemExit("SUPABASE_DB_URL is not configured.")
    queries = ["headache", "hedache", "pain", "night", "hearing > acute", "abdominal pain"]
    durations = []
    durations_by_query = defaultdict(list)
    server_durations = []
    server_durations_by_query = defaultdict(list)
    typo_results = []
    connection = psycopg2.connect(db_url)
    try:
        repository = PostgresRepertoryRepository(connection)
        for _ in range(args.repetitions):
            for query in queries:
                started = time.perf_counter()
                results = repository.search_rubrics(query, "KENT", 20)
                elapsed = (time.perf_counter() - started) * 1000
                durations.append(elapsed)
                durations_by_query[query].append(elapsed)
                params = repository.search_params(query, "KENT", 20)
                cursor = connection.cursor()
                try:
                    cursor.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + RUBRIC_SEARCH_SQL, params)
                    explain = cursor.fetchone()[0]
                    server_ms = float(explain[0]["Execution Time"])
                finally:
                    cursor.close()
                server_durations.append(server_ms)
                server_durations_by_query[query].append(server_ms)
                if query == "hedache":
                    typo_results = results
        connection.rollback()
    finally:
        connection.close()

    ordered = sorted(durations)
    p95 = ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]
    server_ordered = sorted(server_durations)
    server_p95 = server_ordered[max(0, math.ceil(0.95 * len(server_ordered)) - 1)]
    typo_hit = any(row["path"].startswith("HEAD > PAIN") and "headache" in row["path"].lower()
                   for row in typo_results)
    print(f"Search requests: {len(durations)} across {len(queries)} queries")
    print(f"Supabase client round-trip p95: {p95:.1f} ms")
    print(f"PostgreSQL execution p95: {server_p95:.1f} ms (target: <150 ms)")
    print("Per-query PostgreSQL p95: " + ", ".join(
        f"{query} {sorted(values)[max(0, math.ceil(0.95 * len(values)) - 1)]:.1f} ms"
        for query, values in server_durations_by_query.items()))
    print("Per-query client p95: " + ", ".join(
        f"{query} {sorted(values)[max(0, math.ceil(0.95 * len(values)) - 1)]:.1f} ms"
        for query, values in durations_by_query.items()))
    print(f"Typo 'hedache' finds HEAD > PAIN > headache: {'PASS' if typo_hit else 'FAIL'}")
    return 0 if server_p95 < 150 and typo_hit else 1


if __name__ == "__main__":
    raise SystemExit(main())
