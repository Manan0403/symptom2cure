"""Copy the answers of the Boericke name review into data/curated/.

    python -m pipeline.normalize.apply_name_answers ANSWERS.csv           # check only
    python -m pipeline.normalize.apply_name_answers ANSWERS.csv --write

The file comes from the review page. "agree" and "other" change the remedy of a printed name, "keep" leaves it,
and "unsure" removes the old match and defers the name, so its links are not loaded. No database is used here.
"""
from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

from pipeline.normalize.remedy_names import alias_norm

DATA = Path(__file__).resolve().parents[2] / "data"
ALIASES = DATA / "curated" / "remedy_aliases.csv"
EXCLUSIONS = DATA / "curated" / "boericke_alias_exclusions.csv"
KENT = DATA / "processed" / "kent" / "remedies.csv"
MONOGRAPHS = DATA / "processed" / "boericke_mm" / "monographs.csv"
COLUMNS = ["key", "printed", "stored_now", "suggested", "decision", "remedy", "note", "reviewed_by", "reviewed_on"]
# The Materia Medica loader gives rows with exactly this value priority over its queue of open questions.
DECIDED_BY = "User-authorized Claude decision"
NEW = "NEW: "


class InvalidAnswers(ValueError):
    pass


def read_csv(path: Path) -> List[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def read_answers(path: Path) -> List[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != COLUMNS:
            raise InvalidAnswers(f"Expected the columns {', '.join(COLUMNS)}.")
        rows = list(reader)
    problems, seen = [], set()
    for line, row in enumerate(rows, 2):
        if None in row or None in row.values():
            raise InvalidAnswers(f"line {line}: too many or too few columns. The file may be cut off.")
        if row["key"].partition(":")[0] not in {"name", "page"}:
            problems.append(f"line {line}: unknown key {row['key']!r}")
        if row["key"] in seen:
            problems.append(f"line {line}: {row['key']} is listed twice")
        seen.add(row["key"])
        if row["decision"] not in {"agree", "other", "keep", "unsure"}:
            problems.append(f"line {line}: unknown decision {row['decision']!r}")
        if row["decision"] == "agree" and not row["suggested"] or row["decision"] == "other" and not row["remedy"]:
            problems.append(f"line {line}: no remedy is named")
        if not row["reviewed_by"].strip():
            problems.append(f"line {line}: no reviewer name")
        try:
            date.fromisoformat(row["reviewed_on"])
        except ValueError:
            problems.append(f"line {line}: bad date {row['reviewed_on']!r}")
    if problems:
        raise InvalidAnswers("\n".join(problems[:20]))
    return rows


def apply(answers: List[dict], aliases: List[dict], exclusions: List[dict], kent: List[dict], monographs: List[dict]):
    """New alias and exclusion rows, leaving every row that no answer names as it was."""
    known = {row["canonical_abbrev"]: "" for row in kent}
    for row in aliases:
        if row["canonical_abbrev"] and not known.get(row["canonical_abbrev"]):
            known[row["canonical_abbrev"]] = "" if row["canonical_abbrev"] in known else row["full_name"]
    for row in aliases:  # a later row may carry the name that the first one lacks
        if row["full_name"] and row["canonical_abbrev"] in known and not known[row["canonical_abbrev"]]:
            known[row["canonical_abbrev"]] = row["full_name"]
    in_kent, taken = {row["canonical_abbrev"] for row in kent}, {alias_norm(name): name for name in known}
    pages = {"page:" + row["title"].split(" -- ")[0].lower().replace(" ", "-"): row["source_abbrev"] for row in monographs}
    created: Dict[str, str] = {}
    changes, deferred, problems = {}, {}, []

    def new_record(name: str, printed: str) -> str:
        if name.lower() not in created:
            text = re.sub(r"[.\s]+", "-", printed.strip()).strip("-")
            abbreviation = text.capitalize() + "."
            if alias_norm(abbreviation) in taken:
                problems.append(f"{name}: the short name {abbreviation} already belongs to {taken[alias_norm(abbreviation)]}")
            created[name.lower()] = abbreviation
            known[abbreviation], taken[alias_norm(abbreviation)] = name, abbreviation
        return created[name.lower()]

    for row in answers:
        kind, _, value = row["key"].partition(":")
        if kind == "page" and row["key"] not in pages:
            problems.append(f"{row['key']}: no such Materia Medica page")
            continue
        source, printed = ("BOERICKE_REP", row["printed"]) if kind == "name" else ("BOERICKE_MM", pages[row["key"]])
        if kind == "name" and alias_norm(printed) != value:
            problems.append(f"{row['key']}: does not match the printed name {printed!r}")
        key = (source, alias_norm(printed))
        if row["decision"] == "keep":
            continue
        note = f"{row['reviewed_by'].strip()}, {row['reviewed_on']}. {row['note'].strip()}".strip()
        if row["decision"] == "unsure":
            if kind == "page":
                problems.append(f"{row['key']}: an unsure page is not supported")
            deferred[key] = (printed, note)
            continue
        target = row["suggested"] if row["decision"] == "agree" else row["remedy"]
        if target.startswith(NEW):
            target = new_record(target[len(NEW):].strip(), printed)
        elif target not in known:
            target = target.split(" ")[0]  # the page writes "Myrt. Myrtus Communis"
        if target not in known:
            problems.append(f"{row['key']}: {target!r} is not a known remedy")
            continue
        if target not in in_kent and not known[target]:
            problems.append(f"{row['key']}: {target} has no full name")
        changes[key] = {"source_code": source, "alias": printed, "canonical_abbrev": target,
                        "full_name": "" if target in in_kent else known[target], "decided_by": DECIDED_BY,
                        "note": ("" if target in in_kent else "Approved remedy record. ") + note}
    if problems:
        raise InvalidAnswers("\n".join(problems[:20]))

    result, done = [], set()
    for row in aliases:
        key = (row["source_code"], alias_norm(row["alias"]))
        if key in deferred:
            continue
        if key in changes:
            if key not in done:
                result.append({**changes[key], "alias": row["alias"]})
                done.add(key)
            continue
        result.append(row)
    result += [row for key, row in changes.items() if key not in done]
    kept = [row for row in exclusions if (row["source_code"], row["alias_norm"]) not in changes.keys() | deferred.keys()]
    kept += [{"source_code": source, "alias": printed, "alias_norm": norm, "decision": "Defer",
              "decided_by": DECIDED_BY, "note": note} for (source, norm), (printed, note) in deferred.items()]
    return result, kept, {abbreviation: known[abbreviation] for abbreviation in created.values()}


def write_csv(path: Path, rows: List[dict]) -> None:
    newline = "\r\n" if b"\r\n" in path.read_bytes() else "\n"
    with path.open(encoding="utf-8", newline="") as handle:
        fields = next(csv.reader(handle))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator=newline)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--write", action="store_true", help="change the curated files; without it nothing is changed")
    args = parser.parse_args(argv)
    try:
        answers = read_answers(args.file)
        aliases, exclusions, created = apply(answers, read_csv(ALIASES), read_csv(EXCLUSIONS), read_csv(KENT), read_csv(MONOGRAPHS))
    except InvalidAnswers as error:
        raise SystemExit(f"FAILED: {error}")
    print(dict(Counter(row["decision"] for row in answers)))
    print(f"{len(created)} new remedies: " + "; ".join(f"{short} {name}" for short, name in created.items()))
    if args.write:
        write_csv(ALIASES, aliases)
        write_csv(EXCLUSIONS, exclusions)
    print("Curated files updated" if args.write else "Checked; nothing was changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
