"""Compare the PostgreSQL Kent ranker with the checked-in legacy Kent CSV sample.

Run from the repository root with `python3 -m backend.scripts.benchmark_new_ranking`.
The script samples paths whose complete remedy/grade sets match after the documented grade
conversion, so it measures ranking parity without mixing in known legacy extract defects.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "db"))

from apply import read_db_url  # noqa: E402
from backend.app.repositories.postgres_repertory import PostgresRepertoryRepository  # noqa: E402
from pipeline.normalize.remedy_names import alias_norm  # noqa: E402


def read_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def stable_path(value: str) -> str:
    value = unicodedata.normalize("NFC", value)
    return ">".join(" ".join(part.split()) for part in value.split(">"))


def legacy_paths(rows: list[dict]) -> dict[int, str]:
    by_id = {int(row["rubric_id"]): row for row in rows}
    cache: dict[int, str] = {}

    def get_path(rubric_id: int, visiting: set[int]) -> str:
        if rubric_id in cache:
            return cache[rubric_id]
        if rubric_id in visiting:
            raise ValueError(f"Cycle in legacy rubric parent chain at {rubric_id}")
        row = by_id[rubric_id]
        parent = row["parent_id"].strip()
        prefix = get_path(int(parent), visiting | {rubric_id}) if parent else ""
        cache[rubric_id] = f"{prefix}>{row['name']}" if prefix else row["name"]
        return cache[rubric_id]

    return {rubric_id: get_path(rubric_id, set()) for rubric_id in by_id}


def legacy_rank(rows: list[dict], selected_ids: set[int], remedies: dict[int, str]) -> dict:
    totals = defaultdict(lambda: [0, 0.0])
    for row in rows:
        if int(row["rubric_id"]) not in selected_ids:
            continue
        key = alias_norm(remedies[int(row["remedy_id"])])
        grade = int(row["grade"])
        totals[key][0] += 1
        totals[key][1] += {1: 3.0, 2: 2.0, 3: 1.0}.get(grade, 1.0)
    return {key: (values[0], values[1]) for key, values in totals.items()}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be positive")

    legacy_rubrics = read_rows(ROOT / "data" / "legacy" / "rubrics_rows.csv")
    legacy_remedies = {int(row["remedy_id"]): row["abbreviation"]
                       for row in read_rows(ROOT / "data" / "legacy" / "remedies_rows.csv")}
    legacy_links = read_rows(ROOT / "data" / "legacy" / "rubric_remedies_rows-v2.csv")
    old_paths = legacy_paths(legacy_rubrics)
    old_id_by_key = {"KENT|" + stable_path(path): rubric_id
                     for rubric_id, path in old_paths.items()}
    key_by_old_id = {rubric_id: key for key, rubric_id in old_id_by_key.items()}

    new_rubrics = read_rows(ROOT / "data/processed/kent/rubrics.csv")
    new_links = read_rows(ROOT / "data/processed/kent/rubric_remedies.csv")
    new_keys = {row["rubric_key"] for row in new_rubrics}

    old_signature = defaultdict(set)
    for row in legacy_links:
        old_id = int(row["rubric_id"])
        key = key_by_old_id.get(old_id)
        if key in new_keys:
            old_signature[key].add((alias_norm(legacy_remedies[int(row["remedy_id"])]),
                                    4 - int(row["grade"])))
    new_signature = defaultdict(set)
    for row in new_links:
        new_signature[row["rubric_key"]].add((alias_norm(row["remedy_abbrev"]), int(row["grade"])))

    clean_keys = sorted(key for key in old_signature
                        if old_signature[key] and old_signature[key] == new_signature[key])
    sample_keys = clean_keys[::max(1, len(clean_keys) // args.limit)][:args.limit]
    if len(sample_keys) < args.limit:
        sample_keys = clean_keys[:args.limit]
    if not sample_keys:
        raise SystemExit("No legacy rubric paths have identical converted remedy/grade sets.")

    import psycopg2

    db_url = read_db_url()
    if not db_url:
        raise SystemExit("SUPABASE_DB_URL is not configured.")
    connection = psycopg2.connect(db_url)
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT rubric_key, rubric_id FROM public.rubric "
                        "WHERE repertory_id = 1 AND rubric_key = ANY(%s)", (sample_keys,))
            id_by_key = {key: int(rubric_id) for key, rubric_id in cur.fetchall()}
        if len(id_by_key) != len(sample_keys):
            missing = sorted(set(sample_keys) - set(id_by_key))
            raise SystemExit(f"The database is missing sample rubric keys: {missing[:5]}")

        rubric_ids = [id_by_key[key] for key in sample_keys]
        started = time.perf_counter()
        actual_rows = PostgresRepertoryRepository(connection).rank_single(rubric_ids)
        query_ms = (time.perf_counter() - started) * 1000
        actual = {alias_norm(row["abbreviation"]):
                  (row["coverage_count"], row["total_score"]) for row in actual_rows}
        expected = legacy_rank(legacy_links,
                               {old_id_by_key[key] for key in sample_keys}, legacy_remedies)
        if set(actual) != set(expected):
            raise SystemExit(f"Remedy mismatch: missing={sorted(set(expected)-set(actual))[:10]}, "
                             f"extra={sorted(set(actual)-set(expected))[:10]}")
        differences = [(key, expected[key], actual[key]) for key in expected
                       if expected[key][0] != actual[key][0]
                       or abs(expected[key][1] - actual[key][1]) > 1e-8]
        if differences:
            raise SystemExit(f"Ranking parity failed ({len(differences)} remedy totals differ): "
                             f"{differences[:10]}")
        print(f"Parity: PASS — {len(sample_keys)} legacy rubrics, {len(expected)} remedies")
        print(f"Rank query: {query_ms:.1f} ms (target: <300 ms for 20 rubrics)")
        print("The timer covers one ranking query and result fetch; initial ID lookup and connection "
              "setup are excluded.")
        if len(sample_keys) != args.limit:
            print(f"Note: only {len(sample_keys)} clean common paths were available.")
        return 0 if len(sample_keys) == args.limit and query_ms < 300 else 1
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
