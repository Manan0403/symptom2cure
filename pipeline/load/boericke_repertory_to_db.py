"""Validate and load the in-scope Boericke Repertory (Expansion Plan P2.4).

Run the P2.2 resolver first. This loader refuses to write anything if a scoped rubric,
remedy alias, grade, or hierarchy fails validation.
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.load.db import connect, copy_rows  # noqa: E402
from pipeline.normalize.remedy_names import alias_norm  # noqa: E402

DATA = ROOT / "data"
PROCESSED = DATA / "processed" / "boericke_rep"
REPORT = DATA / "processed" / "reports" / "boericke_repertory.md"
SCOPE = DATA / "curated" / "boericke_scope.yaml"
RESOLUTIONS = DATA / "processed" / "boericke_alias_resolutions.csv"
REVIEW = DATA / "processed" / "boericke_alias_review_for_doctor.csv"
NEW_REMEDIES_REVIEW = DATA / "processed" / "boericke_rep_new_remedy_review_for_doctor.csv"
COMBINED_REVIEW = DATA / "processed" / "boericke_p2_4_review_for_doctor.csv"
EXCLUSIONS = DATA / "curated" / "boericke_alias_exclusions.csv"


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def select_scope(rubrics: list[dict], scope: dict) -> list[dict]:
    sections = scope["sections"]
    # `chapter` is the section, whichever page it was printed on: long sections continue on
    # respiratory2.htm, respiratory3.htm and so on.
    stems = {r["chapter"] for r in rubrics}
    missing = set(sections) - stems
    if missing:
        raise ValueError("Scope section stems missing from parser output: " + ", ".join(sorted(missing)))
    mains: dict[str, set[str]] = {}
    for row in rubrics:
        stem = row["chapter"]
        if row["depth"] == "1":
            mains.setdefault(stem, set()).add(row["main_key"])
    errors = []
    for stem, config in sections.items():
        included = config["include"]
        if included != "all":
            errors.extend(f"{stem}: unknown level-1 rubric {name!r}"
                          for name in included if name not in mains.get(stem, set()))
    if errors:
        raise ValueError("Invalid curated scope:\n  " + "\n  ".join(errors))
    selected = []
    for row in rubrics:
        stem = row["chapter"]
        config = sections.get(stem)
        if not config:
            continue
        included = config["include"]
        if included == "all" or row["depth"] == "0" or row["main_key"] in included:
            selected.append(row)
    return selected


def validate_inputs(hold_undecided: bool = False) -> dict:
    rubrics = select_scope(read_csv(PROCESSED / "rubrics.csv"), yaml.safe_load(SCOPE.read_text()))
    keys = {row["rubric_key"] for row in rubrics}
    duplicate_keys = [key for key, count in Counter(r["rubric_key"] for r in rubrics).items() if count > 1]
    links = [row for row in read_csv(PROCESSED / "rubric_remedies.csv") if row["rubric_key"] in keys]
    duplicates = [pair for pair, count in Counter((r["rubric_key"], r["remedy_abbrev"]) for r in links).items() if count > 1]
    resolutions = {row["alias_norm"]: row for row in read_csv(RESOLUTIONS)
                   if row["source_code"] == "BOERICKE_REP"}
    exclusions = {row["alias_norm"]: row for row in read_csv(EXCLUSIONS)
                  if row["source_code"] == "BOERICKE_REP"}
    excluded_links = [row for row in links if alias_norm(row["remedy_abbrev"]) in exclusions]
    active_links = [row for row in links if alias_norm(row["remedy_abbrev"]) not in exclusions]
    unresolved = Counter(r["remedy_abbrev"] for r in active_links
                         if alias_norm(r["remedy_abbrev"]) not in resolutions)
    unknown_targets = sorted({resolutions[alias_norm(r["remedy_abbrev"])]["canonical_abbrev"]
                              for r in active_links if alias_norm(r["remedy_abbrev"]) in resolutions})
    target_set = {row["canonical_abbrev"] for row in read_csv(DATA / "processed" / "kent" / "remedies.csv")}
    curated_aliases = [row for row in read_csv(DATA / "curated" / "remedy_aliases.csv")
                       if row["source_code"] in {"BOERICKE_REP", "BOERICKE_MM"}]
    approved_new: dict[str, str] = {}
    conflicting_names = []
    for row in curated_aliases:
        canon, full_name = row.get("canonical_abbrev", "").strip(), row.get("full_name", "").strip()
        if canon and full_name and row.get("note", "").startswith("Approved") and canon not in target_set:
            if canon in approved_new and approved_new[canon] != full_name:
                conflicting_names.append(canon)
            approved_new[canon] = full_name
    target_set.update(approved_new)
    unknown_targets = sorted(set(unknown_targets) - target_set)
    candidate_groups: dict[str, dict] = {}
    for row in active_links:
        resolution = resolutions.get(alias_norm(row["remedy_abbrev"]))
        if not resolution or resolution["canonical_abbrev"] not in unknown_targets:
            continue
        group = candidate_groups.setdefault(resolution["canonical_abbrev"],
            {"aliases": set(), "occurrences": 0, "examples": []})
        group["aliases"].add(row["remedy_abbrev"])
        group["occurrences"] += 1
        if len(group["examples"]) < 5 and row["rubric_key"] not in group["examples"]:
            group["examples"].append(row["rubric_key"])
    new_remedy_candidates = [{"canonical_abbrev": canonical,
        "printed_aliases": " | ".join(sorted(candidate_groups[canonical]["aliases"])),
        "occurrences": candidate_groups[canonical]["occurrences"],
        "example_rubrics": " | ".join(candidate_groups[canonical]["examples"]),
        "proposed_full_name": "", "doctor_decision": "", "decided_by": "",
        "note": "Confirm remedy identity and full name; do not infer from abbreviation."}
        for canonical in unknown_targets]
    invalid_grades = [r for r in links if r["grade"] not in {"1", "2"}]
    parents = {r["rubric_key"]: r.get("parent_key", "") for r in rubrics}
    orphans = [key for key, parent in parents.items() if parent and parent not in keys]
    errors = []
    if duplicate_keys: errors.append(f"duplicate rubric keys: {len(duplicate_keys)}")
    if unresolved: errors.append(f"unresolved in-scope remedy aliases: {sum(unresolved.values())} occurrences across {len(unresolved)} aliases")
    if unknown_targets and not hold_undecided: errors.append(f"canonical remedy targets missing from Kent/approved remedy records: {len(unknown_targets)}")
    if conflicting_names: errors.append(f"approved new remedy abbreviations have conflicting full names: {len(set(conflicting_names))}")
    if invalid_grades: errors.append(f"invalid grades (expected 1 or 2): {len(invalid_grades)}")
    if orphans: errors.append(f"rubrics with missing parents: {len(orphans)}")
    resolved_by_rubric_remedy: dict[tuple[str, str], int] = {}
    collapsed = []
    canonical_duplicates = []
    for row in active_links:
        norm = alias_norm(row["remedy_abbrev"])
        resolution = resolutions.get(norm)
        if not resolution:
            continue
        key = (row["rubric_key"], resolution["canonical_abbrev"])
        grade = int(row["grade"])
        if key in resolved_by_rubric_remedy:
            canonical_duplicates.append((key[0], key[1], row["remedy_abbrev"]))
            resolved_by_rubric_remedy[key] = max(resolved_by_rubric_remedy[key], grade)
        else:
            resolved_by_rubric_remedy[key] = grade
    collapsed = [{"rubric_key": key[0], "remedy_abbrev": key[1], "grade": grade}
                 for key, grade in resolved_by_rubric_remedy.items()]
    held = set(unknown_targets) if hold_undecided else set()
    held_links = [row for row in collapsed if row["remedy_abbrev"] in held]
    collapsed = [row for row in collapsed if row["remedy_abbrev"] not in held]
    return {"rubrics": rubrics, "links": active_links, "source_links": links,
            "excluded_links": excluded_links, "exclusions": exclusions, "load_links": collapsed,
            "held_links": held_links,
            "canonical_duplicates": canonical_duplicates, "resolutions": resolutions,
            "unresolved": unresolved, "unknown_targets": unknown_targets,
            "new_remedy_candidates": new_remedy_candidates,
            "approved_new_remedies": approved_new, "conflicting_names": sorted(set(conflicting_names)),
            "duplicate_keys": duplicate_keys, "duplicates": duplicates,
            "invalid_grades": invalid_grades, "orphans": orphans, "errors": errors}


def render(report: dict, load_stats: dict | None = None) -> str:
    lines = ["# Boericke Repertory validation and load report", "",
             f"- Validation: **{'PASS' if not report['errors'] else 'BLOCKED — database unchanged'}**",
             f"- Scoped rubrics: **{len(report['rubrics'])}**",
             f"- Scoped rubric–remedy links: **{len(report['links'])}**",
             f"- Explicitly deferred/rejected source links excluded: **{len(report['excluded_links'])}** across **{len({alias_norm(r['remedy_abbrev']) for r in report['excluded_links']})}** normalized aliases",
             f"- Distinct canonical rubric–remedy pairs to load: **{len(report['load_links'])}** (repeated aliases for one remedy are collapsed at the strongest grade)",
             f"- Duplicate rubric keys: **{len(report['duplicate_keys'])}**",
             f"- Repeated source rubric–remedy rows (collapsed on load): **{len(report['duplicates'])}**",
             f"- Unresolved alias occurrences: **{sum(report['unresolved'].values())}** across **{len(report['unresolved'])}** printed aliases",
             f"- Invalid grades: **{len(report['invalid_grades'])}**",
             f"- Canonical remedies needing approved master records: **{len(report['unknown_targets'])}**",
             f"- Missing rubric parents: **{len(report['orphans'])}**"]
    if report["held_links"]:
        lines.append(f"- Links held back until the remedy is decided: **{len(report['held_links'])}** (their rubrics are loaded)")
    if report["errors"]:
        lines += ["", "## Blocking validation findings", ""] + [f"- {error}" for error in report["errors"]]
    if report["unresolved"]:
        lines += ["", "## Unresolved aliases in scope", "", "| Printed alias | Occurrences |", "|---|---:|"]
        lines += [f"| {alias} | {count} |" for alias, count in sorted(report["unresolved"].items())]
    if report["unknown_targets"]:
        lines += ["", f"- Combined doctor review sheet (unresolved aliases and missing remedy identities): `{COMBINED_REVIEW.relative_to(ROOT)}`",
                  f"- Remedy master-record details: `{NEW_REMEDIES_REVIEW.relative_to(ROOT)}`"]
    if report["canonical_duplicates"]:
        lines += ["", "## Repeated canonical remedies within a rubric", "",
                  "Parser entries that resolve to the same canonical remedy are written once at the strongest listed grade.", "",
                  f"- Repeated alias rows: **{len(report['canonical_duplicates'])}**"]
    if load_stats:
        lines += ["", "## Database load", "", f"- Mode: {'dry run (rolled back)' if load_stats['dry_run'] else 'committed'}",
                  f"- Rubrics: {load_stats['rubrics']}", f"- Links: {load_stats['links']}",
                  f"- Duration: {load_stats['seconds']} s"]
    return "\n".join(lines) + "\n"


def load(conn, report: dict, dry_run: bool = False) -> dict:
    started = time.monotonic()
    cur = conn.cursor()
    cur.execute("SELECT set_config('statement_timeout','10min',true)")
    cur.execute("SELECT repertory_id FROM repertory WHERE code = 'BOERICKE_REP'")
    found = cur.fetchone()
    if not found:
        raise SystemExit("BOERICKE_REP is not seeded; apply pending database migrations first.")
    repertory_id = found[0]
    for canonical, full_name in report["approved_new_remedies"].items():
        cur.execute("INSERT INTO remedy(canonical_abbrev,full_name) VALUES (%s,%s) ON CONFLICT(canonical_abbrev) DO NOTHING",
                    (canonical, full_name))
    used_aliases = {r["remedy_abbrev"] for r in report["links"]}
    alias_by_norm = {alias_norm(alias): alias for alias in sorted(used_aliases)
                     if alias_norm(alias) in report["resolutions"]}
    alias_rows = [(alias, norm, report["resolutions"][norm]["canonical_abbrev"])
                  for norm, alias in alias_by_norm.items()]
    cur.execute("CREATE TEMP TABLE s_alias(alias text, alias_norm text, canonical_abbrev text) ON COMMIT DROP")
    copy_rows(cur, "s_alias", ["alias", "alias_norm", "canonical_abbrev"], alias_rows)
    cur.execute("""INSERT INTO remedy_alias(remedy_id,source_code,alias,alias_norm)
        SELECT r.remedy_id,'BOERICKE_REP',a.alias,a.alias_norm FROM s_alias a
        JOIN remedy r ON r.canonical_abbrev=a.canonical_abbrev
        ON CONFLICT(source_code,alias_norm) DO UPDATE SET remedy_id=EXCLUDED.remedy_id,alias=EXCLUDED.alias""")
    cur.execute("CREATE TEMP TABLE s_rubric(rubric_key text,parent_key text,chapter text,main_key text,name text,path text,depth smallint,sort_order int,see_also text,source_page text,source_anchor text) ON COMMIT DROP")
    fields = ["rubric_key", "parent_key", "chapter", "main_key", "name", "path", "depth", "sort_order", "see_also", "source_page", "source_anchor"]
    copy_rows(cur, "s_rubric", fields, ([r.get(k, "") for k in fields] for r in report["rubrics"]))
    cur.execute("""INSERT INTO rubric(repertory_id,rubric_key,chapter,name,main_key,path,depth,sort_order,see_also,source_page,source_anchor)
        SELECT %s,rubric_key,chapter,name,COALESCE(NULLIF(main_key,''),chapter),path,depth,sort_order,NULLIF(see_also,''),source_page,NULLIF(source_anchor,'') FROM s_rubric
        ON CONFLICT(rubric_key) DO UPDATE SET chapter=EXCLUDED.chapter,name=EXCLUDED.name,main_key=EXCLUDED.main_key,path=EXCLUDED.path,depth=EXCLUDED.depth,sort_order=EXCLUDED.sort_order,see_also=EXCLUDED.see_also,source_page=EXCLUDED.source_page,source_anchor=EXCLUDED.source_anchor""", (repertory_id,))
    cur.execute("UPDATE rubric child SET parent_id=parent.rubric_id FROM s_rubric s LEFT JOIN rubric parent ON parent.rubric_key=s.parent_key WHERE child.rubric_key=s.rubric_key")
    cur.execute("DELETE FROM rubric_remedy rr USING rubric r WHERE rr.rubric_id=r.rubric_id AND r.repertory_id=%s", (repertory_id,))
    cur.execute("CREATE TEMP TABLE s_link(rubric_key text,remedy_abbrev text,grade smallint) ON COMMIT DROP")
    copy_rows(cur,"s_link",["rubric_key","remedy_abbrev","grade"],((l["rubric_key"],l["remedy_abbrev"],l["grade"]) for l in report["load_links"]))
    cur.execute("""INSERT INTO rubric_remedy(rubric_id,remedy_id,grade)
        SELECT r.rubric_id,m.remedy_id,s.grade FROM s_link s JOIN rubric r USING(rubric_key)
        JOIN remedy m ON m.canonical_abbrev=s.remedy_abbrev""")
    cur.execute("UPDATE rubric r SET remedy_count=(SELECT count(*) FROM rubric_remedy rr WHERE rr.rubric_id=r.rubric_id) WHERE r.repertory_id=%s",(repertory_id,))
    cur.execute("SELECT count(*) FROM rubric WHERE repertory_id=%s",(repertory_id,)); rubric_count=cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM rubric_remedy rr JOIN rubric r USING(rubric_id) WHERE r.repertory_id=%s",(repertory_id,)); link_count=cur.fetchone()[0]
    if rubric_count != len(report["rubrics"]) or link_count != len(report["load_links"]):
        conn.rollback(); raise SystemExit(f"Load count mismatch (rubrics {rubric_count}/{len(report['rubrics'])}, links {link_count}/{len(report['load_links'])}); transaction rolled back.")
    if dry_run: conn.rollback()
    else: conn.commit()
    return {"rubrics":rubric_count,"links":link_count,"dry_run":dry_run,"seconds":round(time.monotonic()-started,1)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--validate-only", action="store_true")
    parser.add_argument("--hold-undecided", action="store_true",
                        help="load everything except links to remedies that still need a decision")
    args = parser.parse_args(argv)
    report = validate_inputs(args.hold_undecided)
    NEW_REMEDIES_REVIEW.parent.mkdir(parents=True, exist_ok=True)
    with NEW_REMEDIES_REVIEW.open("w", newline="", encoding="utf-8") as handle:
        fields = ["canonical_abbrev", "printed_aliases", "occurrences", "example_rubrics",
                  "proposed_full_name", "doctor_decision", "decided_by", "note"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(report["new_remedy_candidates"])
    unresolved_rows = [row for row in read_csv(REVIEW)
                       if row.get("source_code") == "BOERICKE_REP" and
                       row.get("alias") in report["unresolved"]]
    combined_fields = ["review_type", "source_code", "source_alias", "normalized_alias", "occurrences",
                       "canonical_abbrev", "full_name", "suggestion_1", "score_1", "suggestion_2",
                       "score_2", "suggestion_3", "score_3", "example_rubrics", "doctor_decision",
                       "approved_canonical_abbrev", "decided_by", "note"]
    combined_rows = []
    for row in unresolved_rows:
        combined_rows.append({"review_type": "unresolved_alias", "source_code": row.get("source_code"),
            "source_alias": row.get("alias"), "normalized_alias": row.get("alias_norm"),
            "occurrences": row.get("occurrences"), "full_name": row.get("full_name"),
            **{field: row.get(field, "") for field in combined_fields if field.startswith("suggestion_") or field.startswith("score_")},
            "doctor_decision": row.get("doctor_decision", ""),
            "approved_canonical_abbrev": row.get("approved_canonical_abbrev", ""),
            "decided_by": row.get("decided_by", ""),
            "note": "Confirm the printed source abbreviation and add the approved decision to data/curated/remedy_aliases.csv."})
    for row in report["new_remedy_candidates"]:
        combined_rows.append({"review_type": "canonical_remedy_record", "source_code": "BOERICKE_REP",
            "source_alias": row["printed_aliases"], "normalized_alias": "", "occurrences": row["occurrences"],
            "canonical_abbrev": row["canonical_abbrev"], "full_name": "", "example_rubrics": row["example_rubrics"],
            "doctor_decision": "", "approved_canonical_abbrev": "", "decided_by": "",
            "note": row["note"]})
    with COMBINED_REVIEW.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=combined_fields)
        writer.writeheader()
        writer.writerows(combined_rows)
    if not report["errors"] and not report["unknown_targets"]:
        # The SQL load also verifies that every target exists in the live canonical remedy table.
        pass
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(render(report), encoding="utf-8")
    if report["errors"]:
        print(REPORT.read_text(encoding="utf-8"))
        raise SystemExit("Boericke validation failed; database was not modified.")
    if args.validate_only:
        print(REPORT.read_text(encoding="utf-8")); return 0
    conn=connect()
    try:
        stats=load(conn,report,args.dry_run)
    finally:
        conn.close()
    REPORT.write_text(render(report,stats),encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8")); return 0


if __name__ == "__main__":
    raise SystemExit(main())
