"""Load the doctor's reviewed links into the database (plan §5, step 5).

    python -m pipeline.concordance.import_links answers.csv           # check only, changes nothing
    python -m pipeline.concordance.import_links answers.csv --commit

The file comes from the review page. Links are stored by rubric key, so they survive a reload of the books.
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import date
from pathlib import Path
from typing import List, Optional

COLUMNS = ["kent_key", "boericke_key", "relation", "reviewed_by", "reviewed_on", "note"]
LINKS = {"equivalent", "a_broader", "a_narrower", "related"}
NO_COUNTERPART = "none"


class InvalidFile(ValueError):
    pass


def read_answers(path: Path) -> List[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != COLUMNS:
            raise InvalidFile(f"Expected the columns {', '.join(COLUMNS)}.")
        rows = list(reader)
    problems, seen = [], set()
    linked = {row["kent_key"] for row in rows if row["relation"] in LINKS}
    for line, row in enumerate(rows, 2):
        relation, pair = row["relation"], (row["kent_key"], row["boericke_key"])
        if relation not in LINKS | {"rejected", NO_COUNTERPART}:
            problems.append(f"line {line}: unknown answer {relation!r}")
        if not row["kent_key"].startswith("KENT|"):
            problems.append(f"line {line}: not a Kent entry")
        if relation == NO_COUNTERPART:
            if row["boericke_key"] or row["kent_key"] in linked:
                problems.append(f"line {line}: 'no match' conflicts with a link")
        elif not row["boericke_key"].startswith("BOERICKE_REP|"):
            problems.append(f"line {line}: not a Boericke entry")
        if pair in seen:
            problems.append(f"line {line}: the same pair is listed twice")
        seen.add(pair)
        if not (row["reviewed_by"] or "").strip():
            problems.append(f"line {line}: no reviewer name")
        try:
            date.fromisoformat(row["reviewed_on"])
        except (TypeError, ValueError):
            problems.append(f"line {line}: bad date {row['reviewed_on']!r}")
    if problems:
        raise InvalidFile("\n".join(problems[:20]))
    return rows


def import_answers(connection, rows: List[dict]) -> int:
    """Insert or update every reviewed pair. The caller commits. Links that the file does not name are left alone."""
    pairs = [row for row in rows if row["relation"] != NO_COUNTERPART]
    keys = sorted({row[side] for row in pairs for side in ("kent_key", "boericke_key")})
    with connection.cursor() as cursor:
        cursor.execute("SELECT rubric_key, rubric_id FROM public.rubric WHERE rubric_key = ANY(%s)", (keys,))
        ids = dict(cursor.fetchall())
        missing = [key for key in keys if key not in ids]
        if missing:
            raise InvalidFile(f"{len(missing)} entries are not in the database, so nothing was imported:\n" + "\n".join(missing[:20]))
        for row in pairs:
            rejected = row["relation"] == "rejected"
            cursor.execute("""
                INSERT INTO public.rubric_link (rubric_a, rubric_b, relation, status, method, reviewed_by, reviewed_at, note)
                VALUES (%s, %s, %s, %s, 'manual', %s, %s, %s)
                ON CONFLICT (rubric_a, rubric_b) DO UPDATE SET
                  relation = EXCLUDED.relation, status = EXCLUDED.status, method = EXCLUDED.method,
                  reviewed_by = EXCLUDED.reviewed_by, reviewed_at = EXCLUDED.reviewed_at, note = EXCLUDED.note""",
                (ids[row["kent_key"]], ids[row["boericke_key"]], "related" if rejected else row["relation"],
                 "rejected" if rejected else "verified", row["reviewed_by"].strip(), row["reviewed_on"], row["note"] or None))
    return len(pairs)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--commit", action="store_true", help="save to the database; without it nothing is changed")
    args = parser.parse_args(argv)
    try:
        rows = read_answers(args.file)
        print(dict(Counter(row["relation"] for row in rows)))
        from pipeline.load.db import connect
        connection = connect()
        try:
            count = import_answers(connection, rows)
            if args.commit:
                connection.commit()
            else:
                connection.rollback()
        finally:
            connection.close()
    except InvalidFile as error:
        raise SystemExit(f"FAILED: {error}")
    print(f"{count} links {'saved' if args.commit else 'checked; nothing was changed'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
