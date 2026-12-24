"""Load the parsed Kent repertory into the new schema (Plan task P1.4).

    python3 -m pipeline.parsers.kent_repertory     # first: parse the cached pages
    python3 -m pipeline.load.kent_to_db            # then: load the in-scope part into the DB
    python3 -m pipeline.load.kent_to_db --dry-run  # everything except COMMIT

Reads  data/processed/kent/*.csv and data/curated/kent_scope.yaml
Writes remedy, remedy_alias (source KENT), rubric + rubric_remedy (repertory KENT);
       report: data/processed/kent/load_report.md

Safe to re-run:
  * remedies are upserted by canonical_abbrev (remedy_id never changes)
  * rubrics are upserted by rubric_key, so their rubric_id — and every rubric_link the doctor
    has reviewed — survives a reload; rubrics that left the scope are deleted
  * rubric_remedy rows of Kent are replaced
All of it runs in ONE transaction: on any error nothing changes.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
from pipeline.load.db import connect, copy_rows  # noqa: E402

PROCESSED = REPO_ROOT / "data" / "processed" / "kent"
REPORT_FILE = REPO_ROOT / "data" / "processed" / "reports" / "kent.md"
SCOPE_FILE = REPO_ROOT / "data" / "curated" / "kent_scope.yaml"
KENT_REPERTORY_ID = 1
# Bulk loads are one transaction; Supabase's default 2-minute statement timeout is too short for
# the rubric/link count checks on the full scoped dataset. SET LOCAL confines this limit to a load.
LOAD_STATEMENT_TIMEOUT = "10min"


class ScopeError(Exception):
    pass


def read_csv(path: Path) -> List[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def select_in_scope(rubrics: List[dict], scope: dict) -> List[dict]:
    """Apply kent_scope.yaml. Fails on any chapter / main-rubric name that does not exist."""
    chapters = scope["chapters"]
    mains: Dict[str, set] = {}
    chapter_names = {r["chapter"] for r in rubrics}
    for r in rubrics:
        if r["depth"] == "1":
            mains.setdefault(r["chapter"], set()).add(r["main_key"])
    problems = []
    for ch, cfg in chapters.items():
        if ch not in chapter_names:
            problems.append(f"chapter {ch!r} not found")
        elif cfg["include"] != "all":
            problems += [f"{ch}: main rubric {m!r} not found" for m in cfg["include"] if m not in mains.get(ch, set())]
    if problems:
        raise ScopeError("kent_scope.yaml does not match the parsed data:\n  " + "\n  ".join(problems))

    out = []
    for r in rubrics:
        cfg = chapters.get(r["chapter"])
        if cfg and (cfg["include"] == "all" or r["depth"] == "0" or r["main_key"] in cfg["include"]):
            out.append(r)
    return out


def count_links_by_rubric(links: List[dict]) -> Dict[str, int]:
    """Count the validated incoming links so stored rubric counts match this load exactly."""
    counts = Counter(link["rubric_key"] for link in links)
    return dict(counts)


def validate_inputs() -> dict:
    """Validate the scoped CSV dataset without opening a database connection."""
    all_rubrics = read_csv(PROCESSED / "rubrics.csv")
    rubrics = select_in_scope(all_rubrics,
                              yaml.safe_load(SCOPE_FILE.read_text(encoding="utf-8")))
    rubric_counts = Counter(r["rubric_key"] for r in rubrics)
    rubric_by_key = {r["rubric_key"]: r for r in rubrics}
    links = [l for l in read_csv(PROCESSED / "rubric_remedies.csv")
             if l["rubric_key"] in rubric_by_key]
    links_per_rubric = Counter(l["rubric_key"] for l in links)
    remedies_by_key = {r["canonical_abbrev"]: r for r in read_csv(PROCESSED / "remedies.csv")}
    grades = Counter()
    errors = []
    invalid_grades = []
    unknown_remedies = []
    seen_links = set()
    duplicate_links = []
    for link in links:
        try:
            grade = int(link["grade"])
        except (TypeError, ValueError):
            invalid_grades.append((link["rubric_key"], link["remedy_abbrev"], link["grade"]))
            continue
        grades[grade] += 1
        if grade not in (1, 2, 3):
            invalid_grades.append((link["rubric_key"], link["remedy_abbrev"], grade))
        pair = (link["rubric_key"], link["remedy_abbrev"])
        if pair in seen_links:
            duplicate_links.append(pair)
        seen_links.add(pair)
        if link["remedy_abbrev"] not in remedies_by_key:
            unknown_remedies.append(pair)

    unresolved_rows = read_csv(PROCESSED / "unresolved_remedies.csv")
    missing_unresolved_context = [r for r in unresolved_rows if not r.get("rubric_key")]
    unresolved_in_scope = [r for r in unresolved_rows
                           if r.get("rubric_key") in rubric_by_key]
    unresolved_occurrences = sum(int(r.get("occurrences") or 0) for r in unresolved_in_scope)
    zero_remedy = [r for r in rubrics if links_per_rubric[r["rubric_key"]] == 0]
    parent_orphans = [r for r in rubrics if r.get("parent_key") and r["parent_key"] not in rubric_by_key]
    duplicate_keys = [key for key, count in rubric_counts.items() if count > 1]

    for label, rows in (("duplicate rubric keys", duplicate_keys),
                        ("duplicate rubric-remedy links", duplicate_links),
                        ("invalid grades", invalid_grades),
                        ("unknown canonical remedies", unknown_remedies),
                        ("rubrics with missing parents", parent_orphans)):
        if rows:
            errors.append(f"{label}: {len(rows)}")
    if unresolved_occurrences:
        errors.append(f"unresolved remedy tokens: {unresolved_occurrences}")
    if missing_unresolved_context:
        errors.append("unresolved_remedies.csv has no rubric context; rerun the Kent parser")

    by_chapter = defaultdict(lambda: {"rubrics": 0, "remedies": set(), "links": 0, "zero_remedy": 0})
    for rubric in rubrics:
        row = by_chapter[rubric["chapter"]]
        row["rubrics"] += 1
        row["links"] += links_per_rubric[rubric["rubric_key"]]
        row["zero_remedy"] += links_per_rubric[rubric["rubric_key"]] == 0
    for link in links:
        by_chapter[rubric_by_key[link["rubric_key"]]["chapter"]]["remedies"].add(link["remedy_abbrev"])
    chapters = {name: {**row, "remedies": len(row["remedies"])} for name, row in by_chapter.items()}
    return {"rubrics": len(rubrics), "links": len(links), "chapters": chapters,
            "remedies": len({l["remedy_abbrev"] for l in links}), "grades": grades,
            "zero_remedy": zero_remedy, "duplicate_keys": duplicate_keys,
            "unresolved_in_scope": unresolved_in_scope,
            "unresolved_occurrences": unresolved_occurrences, "unknown_remedies": unknown_remedies,
            "missing_unresolved_context": missing_unresolved_context,
            "invalid_grades": invalid_grades, "duplicate_links": duplicate_links,
            "parent_orphans": parent_orphans, "errors": errors}


def render_validation(report: dict, db_stats: dict | None = None) -> str:
    grades = report["grades"]
    status = "PASS" if not report["errors"] else "BLOCKED — resolve validation errors before loading"
    lines = ["# Kent validation and load report", "", f"- Validation: **{status}**",
             f"- Scoped rubrics: **{report['rubrics']}** across {len(report['chapters'])} chapters",
             f"- Scoped remedies: **{report['remedies']}**",
             f"- Scoped rubric–remedy links: **{report['links']}**",
             f"- Grade distribution: grade 3: {grades[3]}, grade 2: {grades[2]}, grade 1: {grades[1]}",
             f"- Rubrics with 0 remedies: **{len(report['zero_remedy'])}**",
             f"- Duplicate rubric keys: **{len(report['duplicate_keys'])}**",
             f"- Unresolved tokens in scope: **{report['unresolved_occurrences']}** across {len(report['unresolved_in_scope'])} rubric/token entries",
             f"- Unknown remedy references: **{len(report['unknown_remedies'])}**",
             f"- Invalid grades: **{len(report['invalid_grades'])}**",
             f"- Duplicate rubric–remedy links: **{len(report['duplicate_links'])}**",
             f"- Rubrics with missing parents: **{len(report['parent_orphans'])}**", "",
             "| Chapter | Rubrics | Remedies | Links | Rubrics with 0 remedies |",
             "|---|---:|---:|---:|---:|"]
    lines += [f"| {chapter} | {row['rubrics']} | {row['remedies']} | {row['links']} | {row['zero_remedy']} |"
              for chapter, row in sorted(report["chapters"].items())]
    if report["errors"]:
        lines += ["", "## Validation errors", ""] + [f"- {error}" for error in report["errors"]]
    if report["unresolved_in_scope"]:
        lines += ["", "## Unresolved remedy tokens in scope", "",
                  "| Alias | Chapter | Main rubric | Rubric key | Occurrences |",
                  "|---|---|---|---|---:|"]
        lines += [f"| {r['alias']} | {r['chapter']} | {r['main_key']} | `{r['rubric_key']}` | {r['occurrences']} |"
                  for r in report["unresolved_in_scope"]]
    if db_stats:
        lines += ["", "## Database load", "",
                  f"- Mode: {'dry run (rolled back)' if db_stats['dry_run'] else 'committed'}",
                  f"- Database rubrics: {db_stats['rubrics']}",
                  f"- Database links: {db_stats['links']}",
                  f"- Load duration: {db_stats['seconds']} s"]
    return "\n".join(lines) + "\n"


def load(conn, dry_run: bool = False) -> dict:
    t0 = time.monotonic()
    remedies = read_csv(PROCESSED / "remedies.csv")
    rubrics = select_in_scope(read_csv(PROCESSED / "rubrics.csv"),
                              yaml.safe_load(SCOPE_FILE.read_text(encoding="utf-8")))
    keys = {r["rubric_key"] for r in rubrics}
    links = [l for l in read_csv(PROCESSED / "rubric_remedies.csv") if l["rubric_key"] in keys]

    cur = conn.cursor()
    cur.execute("SELECT set_config('statement_timeout', %s, true)", (LOAD_STATEMENT_TIMEOUT,))
    cur.execute("SELECT code FROM repertory WHERE repertory_id = %s", (KENT_REPERTORY_ID,))
    if cur.fetchone() != ("KENT",):
        raise SystemExit("repertory 1 is not KENT — run `python db/apply.py` first")

    # ---- remedies (shared master list) + Kent aliases
    cur.execute("CREATE TEMP TABLE s_remedy (canonical_abbrev text, full_name text, alias_norm text) ON COMMIT DROP")
    copy_rows(cur, "s_remedy", ["canonical_abbrev", "full_name", "alias_norm"],
              ((r["canonical_abbrev"], r["full_name"], r["alias_norm"]) for r in remedies))
    cur.execute("""
        INSERT INTO remedy (canonical_abbrev, full_name)
        SELECT DISTINCT ON (canonical_abbrev) canonical_abbrev, full_name FROM s_remedy
        ON CONFLICT (canonical_abbrev) DO UPDATE SET full_name = EXCLUDED.full_name""")
    cur.execute("""
        INSERT INTO remedy_alias (remedy_id, source_code, alias, alias_norm)
        SELECT DISTINCT ON (s.alias_norm) r.remedy_id, 'KENT', s.canonical_abbrev, s.alias_norm
        FROM s_remedy s JOIN remedy r USING (canonical_abbrev)
        ON CONFLICT (source_code, alias_norm) DO UPDATE
          SET remedy_id = EXCLUDED.remedy_id, alias = EXCLUDED.alias""")

    # ---- rubrics: upsert by stable key, then wire parents, then drop rubrics that left the scope
    cols = ["rubric_key", "parent_key", "chapter", "main_key", "name", "path", "depth",
            "sort_order", "see_also", "source_page"]
    cur.execute("""CREATE TEMP TABLE s_rubric (rubric_key text, parent_key text, chapter text,
                   main_key text, name text, path text, depth smallint, sort_order int,
                   see_also text, source_page text) ON COMMIT DROP""")
    copy_rows(cur, "s_rubric", cols, ([r[c] for c in cols] for r in rubrics))
    cur.execute("CREATE INDEX ON s_rubric (rubric_key)")
    cur.execute("""
        INSERT INTO rubric (repertory_id, rubric_key, chapter, name, main_key, path, depth,
                            sort_order, see_also, source_page)
        SELECT %s, rubric_key, chapter, name, main_key, path, depth, sort_order, see_also, source_page
        FROM s_rubric
        ON CONFLICT (rubric_key) DO UPDATE SET
          chapter = EXCLUDED.chapter, name = EXCLUDED.name, main_key = EXCLUDED.main_key,
          path = EXCLUDED.path, depth = EXCLUDED.depth, sort_order = EXCLUDED.sort_order,
          see_also = EXCLUDED.see_also, source_page = EXCLUDED.source_page""", (KENT_REPERTORY_ID,))
    cur.execute("""
        UPDATE rubric c SET parent_id = p.rubric_id
        FROM s_rubric s LEFT JOIN rubric p ON p.rubric_key = s.parent_key
        WHERE c.rubric_key = s.rubric_key AND c.parent_id IS DISTINCT FROM p.rubric_id""")
    cur.execute("""
        DELETE FROM rubric r WHERE r.repertory_id = %s
          AND NOT EXISTS (SELECT 1 FROM s_rubric s WHERE s.rubric_key = r.rubric_key)""",
                (KENT_REPERTORY_ID,))
    removed = cur.rowcount

    # ---- rubric_remedy: replace Kent's rows
    cur.execute("""DELETE FROM rubric_remedy rr USING rubric r
                   WHERE rr.rubric_id = r.rubric_id AND r.repertory_id = %s""", (KENT_REPERTORY_ID,))
    cur.execute("CREATE TEMP TABLE s_link (rubric_key text, remedy_abbrev text, grade smallint) ON COMMIT DROP")
    copy_rows(cur, "s_link", ["rubric_key", "remedy_abbrev", "grade"],
              ((l["rubric_key"], l["remedy_abbrev"], l["grade"]) for l in links))
    cur.execute("""
        INSERT INTO rubric_remedy (rubric_id, remedy_id, grade)
        SELECT r.rubric_id, m.remedy_id, s.grade
        FROM s_link s JOIN rubric r ON r.rubric_key = s.rubric_key
                      JOIN remedy m ON m.canonical_abbrev = s.remedy_abbrev""")
    inserted_links = cur.rowcount
    # Derive counts from the same validated input rows rather than aggregating the full live
    # rubric_remedy table. This keeps a reload quick on Supabase and avoids counting another
    # repertory's links. Clear stale counts for Kent rubrics with no incoming links, then update
    # only rubrics represented in this link batch.
    cur.execute("""UPDATE rubric SET remedy_count = 0
                   WHERE repertory_id = %s AND remedy_count <> 0""", (KENT_REPERTORY_ID,))
    link_counts = count_links_by_rubric(links)
    cur.execute("CREATE TEMP TABLE s_rubric_count (rubric_key text PRIMARY KEY, link_count int) ON COMMIT DROP")
    copy_rows(cur, "s_rubric_count", ["rubric_key", "link_count"], link_counts.items())
    cur.execute("""UPDATE rubric r SET remedy_count = c.link_count
                   FROM s_rubric_count c
                   WHERE r.repertory_id = %s AND r.rubric_key = c.rubric_key
                     AND r.remedy_count IS DISTINCT FROM c.link_count""", (KENT_REPERTORY_ID,))

    # ---- checks (any failure -> rollback)
    stats = {}
    for name, sql in {
        "rubrics": "SELECT count(*) FROM rubric WHERE repertory_id = 1",
        "chapters": "SELECT count(*) FROM rubric WHERE repertory_id = 1 AND depth = 0",
        "links": "SELECT count(*) FROM rubric_remedy rr JOIN rubric r USING (rubric_id) WHERE r.repertory_id = 1",
        "remedies": "SELECT count(*) FROM remedy",
        "kent_aliases": "SELECT count(*) FROM remedy_alias WHERE source_code = 'KENT'",
        "orphans": "SELECT count(*) FROM rubric WHERE repertory_id = 1 AND depth > 0 AND parent_id IS NULL",
    }.items():
        cur.execute(sql)
        stats[name] = cur.fetchone()[0]
    grade_counts = Counter()
    cur.execute("""SELECT grade, count(*) FROM rubric_remedy rr JOIN rubric r USING (rubric_id)
                   WHERE r.repertory_id = 1 GROUP BY grade""")
    for g, n in cur.fetchall():
        grade_counts[g] = n
    per_chapter = []
    cur.execute("""SELECT chapter, count(*), sum(remedy_count) FROM rubric WHERE repertory_id = 1
                   GROUP BY chapter ORDER BY min(sort_order)""")
    per_chapter = cur.fetchall()

    expected = {"rubrics": len(rubrics), "links": len(links)}
    problems = []
    if stats["rubrics"] != expected["rubrics"]:
        problems.append(f"rubric count {stats['rubrics']} != {expected['rubrics']} expected")
    if stats["links"] != expected["links"]:
        problems.append(f"link count {stats['links']} != {expected['links']} expected (unknown remedy?)")
    if stats["orphans"]:
        problems.append(f"{stats['orphans']} rubrics without parent")
    if problems:
        conn.rollback()
        raise SystemExit("Load checks failed, nothing was changed:\n  " + "\n  ".join(problems))

    if dry_run:
        conn.rollback()
    else:
        conn.commit()
    stats.update(removed=removed, inserted_links=inserted_links, seconds=round(time.monotonic() - t0, 1),
                 grades=dict(grade_counts), per_chapter=per_chapter, dry_run=dry_run)
    return stats


def render(stats: dict) -> str:
    g = stats["grades"]
    lines = [
        "# Kent → database load report", "",
        f"- Mode: {'DRY RUN (rolled back)' if stats['dry_run'] else 'committed'} in {stats['seconds']} s",
        f"- Rubrics (Kent, in scope): **{stats['rubrics']}** in {stats['chapters']} chapters"
        f" ({stats['removed']} removed as out of scope)",
        f"- Rubric–remedy links: **{stats['links']}** (grade 3: {g.get(3, 0)}, 2: {g.get(2, 0)}, 1: {g.get(1, 0)})",
        f"- Remedies in master list: {stats['remedies']} (Kent aliases: {stats['kent_aliases']})",
        f"- Rubrics without parent: {stats['orphans']}",
        "", "| Chapter | Rubrics | Links |", "|---|---|---|",
    ]
    lines += [f"| {c} | {n} | {l or 0} |" for c, n, l in stats["per_chapter"]]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="run every step and check, then roll back")
    ap.add_argument("--validate-only", action="store_true", help="validate CSV inputs without connecting to PostgreSQL")
    args = ap.parse_args(argv)
    if not (PROCESSED / "rubrics.csv").exists():
        raise SystemExit("Run `python3 -m pipeline.parsers.kent_repertory` first.")
    validation = validate_inputs()
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(render_validation(validation), encoding="utf-8")
    if validation["errors"]:
        print(REPORT_FILE.read_text(encoding="utf-8"))
        raise SystemExit("Kent validation failed; database was not modified.")
    if args.validate_only:
        report = render_validation(validation)
        print(report)
        return 0
    conn = connect()
    try:
        stats = load(conn, dry_run=args.dry_run)
    finally:
        conn.close()
    report = render_validation(validation, stats)
    REPORT_FILE.write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
