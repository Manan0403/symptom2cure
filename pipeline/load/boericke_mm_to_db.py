"""Load Boericke Materia Medica monographs into PostgreSQL (Expansion Plan P3.3).

Run after parsing and alias resolution:
    python3 -m pipeline.parsers.boericke_mm
    python3 -m pipeline.normalize.boericke_aliases
    python3 -m pipeline.load.boericke_mm_to_db --validate-only
    python3 -m pipeline.load.boericke_mm_to_db --dry-run
    python3 -m pipeline.load.boericke_mm_to_db

If review conflicts force coverage below 98%, the safe reviewed subset can be staged with
`--allow-below-link-threshold`; this keeps disputed entries unlinked and reports the incomplete gate.

Only approved curated aliases are used for new remedies. Unresolved/conflicted monographs are
loaded with remedy_id NULL and named in the report; no alias decisions are inferred here.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
from pipeline.load.db import connect, copy_rows  # noqa: E402
from pipeline.normalize.remedy_names import alias_norm  # noqa: E402

DATA = REPO_ROOT / "data"
MM_DIR = DATA / "processed" / "boericke_mm"
MONOGRAPHS = MM_DIR / "monographs.csv"
SECTIONS = MM_DIR / "sections.csv"
RESOLUTIONS = DATA / "processed" / "boericke_alias_resolutions.csv"
CURATED_ALIASES = DATA / "curated" / "remedy_aliases.csv"
SECTION_MAP = DATA / "curated" / "mm_section_map.csv"
KENT_REMEDIES = DATA / "processed" / "kent" / "remedies.csv"
DOCTOR_CONFLICTS = DATA / "processed" / "boericke_alias_conflicts_for_doctor.csv"
REPORT = DATA / "processed" / "reports" / "boericke_mm.md"
BOOK_ID = 1


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def prepare() -> dict:
    monographs = read_csv(MONOGRAPHS)
    sections = read_csv(SECTIONS)
    resolutions = [r for r in read_csv(RESOLUTIONS) if r["source_code"] == "BOERICKE_MM"]
    curated = [r for r in read_csv(CURATED_ALIASES) if r["source_code"] == "BOERICKE_MM"]
    doctor_conflicts = [r for r in read_csv(DOCTOR_CONFLICTS)
                        if r["source_code"] == "BOERICKE_MM" and r.get("conflict_type")]
    # A user-authorized decision in the curated alias table takes precedence over the
    # generated conflict queue. Other queue entries remain held for review.
    approved_keys = {alias_norm(r["alias"]) for r in curated
                     if r.get("decided_by") == "User-authorized Claude decision"
                     and r.get("canonical_abbrev", "").strip()}
    held_aliases = {r["normalized_alias"] for r in doctor_conflicts
                    if r["normalized_alias"] not in approved_keys}
    section_map = {r["printed_heading"].strip().casefold(): r["section_key"]
                   for r in read_csv(SECTION_MAP) if r["book_code"] == "BOERICKE_MM"}
    kent = {r["canonical_abbrev"]: r for r in read_csv(KENT_REMEDIES)}

    errors: list[str] = []
    keys = [r["monograph_key"] for r in monographs]
    if len(keys) != len(set(keys)):
        errors.append("Monograph keys are not unique")
    titles = [r["title"] for r in monographs]
    if len(titles) != len(set(titles)):
        errors.append("Monograph titles are not unique")
    by_alias: dict[str, dict] = {}
    for row in resolutions:
        key = row["alias_norm"]
        if key in by_alias and by_alias[key]["canonical_abbrev"] != row["canonical_abbrev"]:
            errors.append(f"Conflicting resolution for normalized alias {key!r}")
        by_alias[key] = row
    linked, unlinked = [], []
    unlinked_reasons = {}
    for row in monographs:
        norm = alias_norm(row["source_abbrev"])
        resolution = None if norm in held_aliases else by_alias.get(norm)
        if resolution:
            linked.append((row, resolution))
        else:
            unlinked.append(row)
            unlinked_reasons[row["monograph_key"]] = (
                "Held for BHMS identity/conflict review" if norm in held_aliases
                else "No reviewed alias resolves to a canonical remedy"
            )
    if len(linked) / max(1, len(monographs)) < .98:
        errors.append(f"Only {len(linked)}/{len(monographs)} monographs resolve (need 98%)")

    approved_new: dict[str, dict] = {}
    for row in curated:
        canon = row["canonical_abbrev"].strip()
        if canon and canon not in kent and row["note"].startswith("Approved"):
            if not row["full_name"].strip():
                errors.append(f"Approved new remedy {canon!r} has no full_name")
            elif canon in approved_new and approved_new[canon]["full_name"] != row["full_name"]:
                errors.append(f"Approved new remedy {canon!r} has conflicting full names")
            else:
                approved_new[canon] = row
    needed_new = {r["canonical_abbrev"] for _, r in linked if r["canonical_abbrev"] not in kent}
    absent = needed_new - approved_new.keys()
    if absent:
        errors.append("New remedies lack explicit approved curated rows: " + ", ".join(sorted(absent)))
    new_remedies = [(canon, approved_new[canon]["full_name"].strip()) for canon in sorted(needed_new & approved_new.keys())]

    monograph_keys = set(keys)
    section_errors = []
    for row in sections:
        if row["monograph_key"] not in monograph_keys:
            section_errors.append(f"Unknown monograph key {row['monograph_key']}")
        if row["section_key"] not in {"general", "other"} and row["section_key"] not in set(section_map.values()):
            section_errors.append(f"Unmapped section key {row['section_key']!r}")
    if section_errors:
        errors.extend(section_errors[:20])
    section_counts = Counter(r["monograph_key"] for r in sections)
    if any(not section_counts[key] for key in monograph_keys):
        errors.append("At least one monograph has no parsed sections")

    aliases = {}
    for row in resolutions:
        if not row["canonical_abbrev"]:
            continue
        norm = row["alias_norm"]
        if norm in held_aliases:
            continue
        previous = aliases.get(norm)
        if previous and previous["canonical_abbrev"] != row["canonical_abbrev"]:
            errors.append(f"Cannot load colliding alias key {norm!r}")
        aliases[norm] = row
    return {"monographs": monographs, "sections": sections, "linked": linked,
            "unlinked": unlinked, "aliases": list(aliases.values()),
            "new_remedies": new_remedies, "unlinked_reasons": unlinked_reasons,
            "held_aliases": held_aliases, "errors": errors}


def write_report(data: dict, committed: bool = False) -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    out = ["# Boericke Materia Medica load report", "",
           f"Status: {'committed to database' if committed else 'validated; not committed'}", "",
           f"- Monographs: {len(data['monographs']):,}",
           f"- Linked to canonical remedies: {len(data['linked']):,} ({len(data['linked']) / max(1,len(data['monographs'])):.2%})",
           f"- Unlinked for review: {len(data['unlinked']):,}",
           f"- Sections: {len(data['sections']):,}",
           f"- Approved new remedy records: {len(data['new_remedies']):,}",
           f"- BOERICKE_MM aliases loaded: {len(data['aliases']):,}", ""]
    if data["unlinked"]:
        out += ["## Unlinked monographs", "", "| Printed abbreviation | Title | Reason |", "|---|---|---|"]
        out += [f"| {r['source_abbrev']} | {r['title']} | {data['unlinked_reasons'][r['monograph_key']]} |"
                for r in data["unlinked"]]
        out.append("")
    if data["errors"]:
        out += ["## Validation errors", ""] + [f"- {e}" for e in data["errors"]]
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")


def load(conn, data: dict, dry_run: bool = False, allow_below_threshold: bool = False) -> dict:
    cur = conn.cursor()
    cur.execute("SET LOCAL statement_timeout = '10min'")
    cur.execute("""CREATE TEMP TABLE s_remedy(canonical_abbrev text, full_name text) ON COMMIT DROP;
                   CREATE TEMP TABLE s_alias(source_code text, alias text, alias_norm text, canonical_abbrev text) ON COMMIT DROP;
                   CREATE TEMP TABLE s_monograph(monograph_key text, source_abbrev text, canonical_abbrev text,
                     title text, common_name text, source_url text, sort_order int) ON COMMIT DROP;
                   CREATE TEMP TABLE s_section(monograph_key text, section_key text, section_title text,
                     ordinal smallint, body_html text, body_text text, search_text text) ON COMMIT DROP;""")
    copy_rows(cur, "s_remedy", ["canonical_abbrev", "full_name"], data["new_remedies"])
    copy_rows(cur, "s_alias", ["source_code", "alias", "alias_norm", "canonical_abbrev"],
              [(r["source_code"], r["alias"], r["alias_norm"], r["canonical_abbrev"]) for r in data["aliases"]])
    linked = {r["monograph_key"]: resolution["canonical_abbrev"] for r, resolution in data["linked"]}
    mono_rows = [(r["monograph_key"], r["source_abbrev"], linked.get(r["monograph_key"]), r["title"],
                  r["common_name"] or None, f"http://www.homeoint.org/books/boericmm/{r['source_path']}", int(r["sort_order"]))
                 for r in data["monographs"]]
    copy_rows(cur, "s_monograph", ["monograph_key", "source_abbrev", "canonical_abbrev", "title", "common_name", "source_url", "sort_order"], mono_rows)
    copy_rows(cur, "s_section", ["monograph_key", "section_key", "section_title", "ordinal", "body_html", "body_text", "search_text"],
              [(r["monograph_key"], r["section_key"], r["section_title"], int(r["ordinal"]), r["body_html"], r["body_text"], r["search_text"]) for r in data["sections"]])
    cur.execute("INSERT INTO remedy(canonical_abbrev,full_name) SELECT canonical_abbrev,full_name FROM s_remedy ON CONFLICT(canonical_abbrev) DO NOTHING")
    cur.execute("DELETE FROM remedy_alias WHERE source_code='BOERICKE_MM'")
    cur.execute("""INSERT INTO remedy_alias(source_code,alias,alias_norm,remedy_id)
                 SELECT s.source_code,s.alias,s.alias_norm,r.remedy_id FROM s_alias s
                 JOIN remedy r USING(canonical_abbrev)""")
    cur.execute("DELETE FROM mm_monograph WHERE book_id=%s", (BOOK_ID,))
    cur.execute("""INSERT INTO mm_monograph(book_id,remedy_id,title,common_name,source_url,sort_order)
                 SELECT %s,r.remedy_id,s.title,s.common_name,s.source_url,s.sort_order
                 FROM s_monograph s LEFT JOIN remedy r USING(canonical_abbrev)""", (BOOK_ID,))
    cur.execute("""INSERT INTO mm_section(monograph_id,section_key,section_title,ordinal,body_html,body_text,search_text)
                 SELECT m.monograph_id,s.section_key,s.section_title,s.ordinal,s.body_html,s.body_text,s.search_text
                 FROM s_section s JOIN s_monograph src USING(monograph_key)
                 JOIN mm_monograph m ON m.book_id=%s AND m.title=src.title""", (BOOK_ID,))
    cur.execute("""SELECT count(*),count(remedy_id),
                    (SELECT count(*) FROM mm_section s JOIN mm_monograph m USING(monograph_id) WHERE m.book_id=%s)
                 FROM mm_monograph WHERE book_id=%s""", (BOOK_ID, BOOK_ID))
    totals = cur.fetchone()
    cur.execute("""SELECT count(*) FROM mm_section s JOIN mm_monograph m USING(monograph_id)
                 JOIN remedy r USING(remedy_id)
                 WHERE m.book_id=%s AND s.section_key='stomach' AND r.canonical_abbrev='Ars.'
                   AND s.tsv @@ websearch_to_tsquery('english','burning stomach')""", (BOOK_ID,))
    ars_hits = cur.fetchone()[0]
    link_gate_failed = totals[1] < .98 * totals[0]
    if (totals[0] != len(data["monographs"]) or (link_gate_failed and not allow_below_threshold)
            or totals[2] != len(data["sections"]) or ars_hits < 1):
        raise RuntimeError(f"Database acceptance check failed: monographs={totals}, Ars FTS hits={ars_hits}")
    if dry_run:
        conn.rollback()
    else:
        conn.commit()
    return {"monographs": totals[0], "linked": totals[1], "sections": totals[2], "ars_fts_hits": ars_hits}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--validate-only", action="store_true")
    group.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-below-link-threshold", action="store_true",
                        help="Load the safe subset while reporting below-98%% coverage; disputed aliases stay unlinked.")
    args = parser.parse_args()
    data = prepare()
    errors = [e for e in data["errors"] if not (args.allow_below_link_threshold and e.startswith("Only "))]
    if errors:
        write_report(data)
        print("Validation failed:\n- " + "\n- ".join(errors))
        return 1
    print(f"Validated {len(data['monographs'])} monographs: {len(data['linked'])} linked, "
          f"{len(data['unlinked'])} unlinked; {len(data['sections'])} sections; "
          f"{len(data['new_remedies'])} approved new remedies.")
    if args.validate_only:
        write_report(data)
        return 0
    if data["errors"]:
        print("Proceeding with the explicitly allowed reviewed subset; link coverage is below 98%.")
    conn = connect()
    try:
        result = load(conn, data, dry_run=args.dry_run,
                      allow_below_threshold=args.allow_below_link_threshold)
        write_report(data, committed=not args.dry_run)
        print(f"{'Dry-run rolled back' if args.dry_run else 'Committed'}: {result}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
