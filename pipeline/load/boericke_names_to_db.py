"""Bring the Boericke remedy names in the database in line with data/curated/, changing only what differs.

    python -m pipeline.normalize.boericke_aliases                              # first, after a curated change
    python -m pipeline.load.boericke_names_to_db --report FOLDER               # read-only trial
    python -m pipeline.load.boericke_names_to_db --commit --undo-file NEW.json
    python -m pipeline.load.boericke_names_to_db --undo NEW.json --commit

Rubrics, Kent, and the text of the Materia Medica are never touched. Every changed link must come from a printed
name whose remedy changed; anything else means that the files and the database disagree, and nothing is saved.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import List, Optional

from pipeline.load import boericke_mm_to_db, boericke_repertory_to_db
from pipeline.load.db import connect
from pipeline.normalize.remedy_names import alias_norm


class Refused(RuntimeError):
    pass


def wanted() -> dict:
    """What the curated files say, through the same checks as a full load."""
    repertory, pages = boericke_repertory_to_db.validate_inputs(hold_undecided=True), boericke_mm_to_db.prepare()
    errors = repertory["errors"] + [e for e in pages["errors"] if not e.startswith("Only ")]
    if errors:
        raise Refused("\n".join(errors))
    links = {(row["rubric_key"], row["remedy_abbrev"]): row["grade"] for row in repertory["load_links"]}
    held, printed, aliases = set(repertory["unknown_targets"]), defaultdict(set), {}
    for row in repertory["source_links"]:
        name = alias_norm(row["remedy_abbrev"])
        printed[name].add(row["rubric_key"])
        found = repertory["resolutions"].get(name)
        excluded = name in repertory["exclusions"] or not found or found["canonical_abbrev"] in held
        aliases["BOERICKE_REP", name] = None if excluded else (row["remedy_abbrev"], found["canonical_abbrev"])
    for row in pages["aliases"]:
        aliases["BOERICKE_MM", row["alias_norm"]] = (row["alias"], row["canonical_abbrev"])
    names = {**dict(pages["new_remedies"]), **repertory["approved_new_remedies"]}
    monographs = {row["title"]: found["canonical_abbrev"] for row, found in pages["linked"]}
    return {"links": links, "aliases": aliases, "names": names, "monographs": monographs, "printed": printed}


def stored(cursor) -> dict:
    def rows(query):
        cursor.execute(query)
        return cursor.fetchall()
    return {
        "remedies": dict(rows("SELECT canonical_abbrev, coalesce(full_name, '') FROM public.remedy")),
        "links": {(key, short): grade for key, short, grade in rows("""
            SELECT r.rubric_key, m.canonical_abbrev, l.grade FROM public.rubric_remedy AS l
            JOIN public.rubric AS r USING (rubric_id) JOIN public.remedy AS m USING (remedy_id)
            JOIN public.repertory AS b USING (repertory_id) WHERE b.code = 'BOERICKE_REP'""")},
        "aliases": {(source, norm): (alias, short) for source, norm, alias, short in rows("""
            SELECT a.source_code, a.alias_norm, a.alias, m.canonical_abbrev FROM public.remedy_alias AS a
            JOIN public.remedy AS m USING (remedy_id) WHERE a.source_code IN ('BOERICKE_REP', 'BOERICKE_MM')""")},
        "monographs": dict(rows("""
            SELECT p.title, m.canonical_abbrev FROM public.mm_monograph AS p JOIN public.mm_book AS b USING (book_id)
            LEFT JOIN public.remedy AS m USING (remedy_id) WHERE b.code = 'BOERICKE_MM'""")),
    }


def compare(want: dict, have: dict) -> dict:
    """{links, aliases, monographs: [[key, before, after]], remedies: [[short, name]]}; None means absent."""
    aliases = []
    for key, target in sorted(want["aliases"].items()):
        before = have["aliases"].get(key)
        if (before and before[1]) != (target and target[1]):
            aliases.append([list(key), list(before) if before else None, list(target) if target else None])
    links = [[list(key), have["links"].get(key), want["links"].get(key)]
             for key in sorted(have["links"].keys() | want["links"].keys())
             if have["links"].get(key) != want["links"].get(key)]
    monographs = [[title, have["monographs"].get(title), short] for title, short in sorted(want["monographs"].items())
                  if have["monographs"].get(title) != short]
    used = {after[1] for _, _, after in aliases if after} | {after for _, _, after in monographs}
    remedies = sorted([short, want["names"].get(short, "")] for short in used - have["remedies"].keys())

    allowed = defaultdict(set)
    for (source, name), before, after in aliases:
        if source == "BOERICKE_REP":
            for rubric in want["printed"][name]:
                allowed[rubric] |= {side[1] for side in (before, after) if side}
    problems = [f"link not explained by a changed name: {key} {before} -> {after}"
                for key, before, after in links if key[1] not in allowed[key[0]]]
    problems += [f"new remedy without a name: {short}" for short, name in remedies if not name]
    problems += [f"no such Materia Medica page: {title}" for title in want["monographs"] if title not in have["monographs"]]
    if problems:
        raise Refused(f"{len(problems)} problems, nothing was changed:\n" + "\n".join(problems[:20]))
    return {"remedies": remedies, "aliases": aliases, "links": links, "monographs": monographs}


def reverse(change: dict) -> dict:
    return {**{part: [[key, after, before] for key, before, after in change[part]]
               for part in ("links", "aliases", "monographs")}, "remedies": [], "drop_remedies": change["remedies"]}


def write(cursor, change: dict) -> None:
    """Make the change and check it. The caller commits."""
    for short, name in change["remedies"]:
        cursor.execute("INSERT INTO public.remedy (canonical_abbrev, full_name) VALUES (%s, %s)", (short, name))
    columns = [[key[0] for key, _, _ in change["links"]], [key[1] for key, _, _ in change["links"]],
               [before for _, before, _ in change["links"]], [after for _, _, after in change["links"]]]
    planned = """WITH s AS (
        SELECT r.rubric_id, m.remedy_id, c.before, c.after
        FROM unnest(%s::text[], %s::text[], %s::smallint[], %s::smallint[]) AS c (rubric_key, short, before, after)
        JOIN public.rubric AS r USING (rubric_key) JOIN public.remedy AS m ON m.canonical_abbrev = c.short) """
    done = 0
    for step in (
        """DELETE FROM public.rubric_remedy AS l USING s
           WHERE (l.rubric_id, l.remedy_id, l.grade) = (s.rubric_id, s.remedy_id, s.before) AND s.after IS NULL""",
        """UPDATE public.rubric_remedy AS l SET grade = s.after FROM s
           WHERE (l.rubric_id, l.remedy_id, l.grade) = (s.rubric_id, s.remedy_id, s.before) AND s.after IS NOT NULL""",
        """INSERT INTO public.rubric_remedy (rubric_id, remedy_id, grade)
           SELECT rubric_id, remedy_id, after FROM s WHERE before IS NULL""",
    ):
        cursor.execute(planned + step, columns)
        done += cursor.rowcount
    if done != len(change["links"]):
        raise Refused(f"Only {done} of {len(change['links'])} link changes fitted. Nothing was saved.")
    cursor.execute("""UPDATE public.rubric AS r SET remedy_count =
        (SELECT count(*) FROM public.rubric_remedy AS l WHERE l.rubric_id = r.rubric_id)
        WHERE r.rubric_key = ANY(%s)""", (columns[0],))
    for (source, name), before, after in change["aliases"]:
        if after is None:
            cursor.execute("DELETE FROM public.remedy_alias WHERE (source_code, alias_norm) = (%s, %s)", (source, name))
        else:
            cursor.execute("""INSERT INTO public.remedy_alias (remedy_id, source_code, alias, alias_norm)
                SELECT remedy_id, %s, %s, %s FROM public.remedy WHERE canonical_abbrev = %s
                ON CONFLICT (source_code, alias_norm) DO UPDATE SET remedy_id = EXCLUDED.remedy_id, alias = EXCLUDED.alias""",
                (source, after[0], name, after[1]))
        if cursor.rowcount != 1:
            raise Refused(f"The name {name} did not fit. Nothing was saved.")
    for title, before, after in change["monographs"]:
        cursor.execute("""UPDATE public.mm_monograph SET remedy_id = (SELECT remedy_id FROM public.remedy WHERE canonical_abbrev = %s)
            WHERE title = %s AND book_id = (SELECT book_id FROM public.mm_book WHERE code = 'BOERICKE_MM')""", (after, title))
        if cursor.rowcount != 1:
            raise Refused(f"The page {title} did not fit. Nothing was saved.")
    for short, name in change.get("drop_remedies", []):
        cursor.execute("DELETE FROM public.remedy WHERE (canonical_abbrev, full_name) = (%s, %s)", (short, name))


def check(cursor, change: dict, have: dict) -> None:
    """The database must now be exactly what it was plus the change, and nothing else."""
    now, expected = stored(cursor), {part: dict(have[part]) for part in have}
    for part in ("links", "aliases", "monographs"):
        for key, _, after in change[part]:
            key = tuple(key) if isinstance(key, list) else key
            if after is None and part != "monographs":
                expected[part].pop(key, None)
            else:
                expected[part][key] = tuple(after) if isinstance(after, list) else after
    expected["remedies"].update(map(tuple, change["remedies"]))
    for short, _ in change.get("drop_remedies", []):
        expected["remedies"].pop(short, None)
    wrong = [part for part in expected if now[part] != expected[part]]
    if wrong:
        raise Refused(f"The result differs from the plan in {', '.join(wrong)}. Nothing was saved.")


def summary(change: dict) -> str:
    links = change["links"]
    return (f"{len(change['aliases'])} names, {len(change['remedies'])} new remedies, {len(change['monographs'])} pages; links: "
            f"{sum(b is None for _, b, _ in links)} added, {sum(a is None for _, _, a in links)} removed, "
            f"{sum(None not in (b, a) for _, b, a in links)} with another grade; {len({key[0] for key, _, _ in links})} rubrics")


def save_report(folder: Path, change: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    tables = {
        "names": (["book", "name", "remedy_before", "remedy_after"], [[*key, b and b[1], a and a[1]] for key, b, a in change["aliases"]]),
        "links": (["rubric", "remedy", "grade_before", "grade_after"], [[*key, b, a] for key, b, a in change["links"]]),
        "pages": (["page", "remedy_before", "remedy_after"], change["monographs"]),
        "new_remedies": (["short", "name"], change["remedies"]),
    }
    for name, (header, rows) in tables.items():
        with (folder / f"{name}.csv").open("w", newline="", encoding="utf-8-sig") as handle:
            csv.writer(handle).writerows([header, *rows])


def run(connection, change_from, commit: bool, undo_file: Optional[Path] = None) -> dict:
    connection.set_session(readonly=not commit, isolation_level="REPEATABLE READ")
    try:
        with connection.cursor() as cursor:
            have = stored(cursor)
            change = change_from(have)
            if commit:
                if undo_file:
                    with undo_file.open("x", encoding="utf-8") as handle:  # never replaces an earlier undo file
                        json.dump(reverse(change), handle, ensure_ascii=False)
                write(cursor, change)
                check(cursor, change, have)
        if commit:
            connection.commit()
        return change
    finally:
        connection.rollback()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--report", type=Path, help="save the list of changes in this folder")
    parser.add_argument("--commit", action="store_true", help="save to the database; without it the connection is read-only")
    parser.add_argument("--undo-file", type=Path, help="new file that can take the change back")
    parser.add_argument("--undo", type=Path, help="take back the change of this file")
    args = parser.parse_args(argv)
    if args.commit and not args.undo and not args.undo_file:
        parser.error("--commit needs --undo-file")
    try:
        if args.undo:
            change = json.loads(args.undo.read_text(encoding="utf-8"))
            plan = lambda have: change  # noqa: E731
        else:
            want = wanted()
            plan = lambda have: compare(want, have)  # noqa: E731
        connection = connect()
        try:
            change = run(connection, plan, args.commit, args.undo_file)
        finally:
            connection.close()
    except Refused as error:
        raise SystemExit(f"FAILED: {error}")
    print(summary(change))
    if args.report:
        save_report(args.report, change)
    print("Saved to the database" if args.commit else "Read-only trial; nothing was changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
