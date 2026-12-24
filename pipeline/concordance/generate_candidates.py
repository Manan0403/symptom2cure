"""Suggest Boericke matches for Kent rubrics and build the doctor's offline review page (plan §5, P4.2).

    python -m pipeline.concordance.generate_candidates --depth 0

Reads the parsed books and the curated scope. Writes only to data/processed/concordance/, never to the
database: the doctor's answers are imported later by `import_links`.

Two of the plan's three signals are used, with equal weight: shared words and shared remedies. The third,
a language model, needs a large download and is not included.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from pipeline.load.boericke_repertory_to_db import select_scope as select_boericke
from pipeline.load.kent_to_db import select_in_scope as select_kent
from pipeline.normalize.remedy_names import alias_norm, fold

ROOT = Path(__file__).resolve().parents[2]
CURATED, PROCESSED = ROOT / "data" / "curated", ROOT / "data" / "processed"
OUTPUT = PROCESSED / "concordance"
PAGE = Path(__file__).with_name("review_page.html")
MAX_KENT_RUBRICS = 400
SUGGESTIONS = 5
GRADE_MAX = {"KENT": 3, "BOERICKE_REP": 2}


class ScopeTooLarge(ValueError):
    pass


def read_csv(path: Path) -> List[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class Words:
    """Turns a heading into comparable words, using the curated synonym list."""

    def __init__(self, config: dict):
        self.ignore = set(config["ignore"])
        self.replace = {phrase: words.split() for phrase, words in config["replace"].items()}
        phrases = sorted(self.replace, key=lambda phrase: (-len(phrase), phrase))
        self.pattern = re.compile(r"\b(" + "|".join(map(re.escape, phrases)) + r")\b")

    def __call__(self, text: str) -> frozenset:
        text = " ".join(re.findall(r"[a-z]+", fold(text)))
        text = self.pattern.sub(lambda match: " ".join(self.replace[match.group(1)]), text)
        return frozenset(word for word in text.split() if word not in self.ignore)


def word_similarity(a: frozenset, b: frozenset) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def remedy_similarity(kent: Dict[str, int], boericke: Dict[str, int]) -> float:
    """Weighted Jaccard of the two remedy lists, with grades scaled to each book's highest grade."""
    names = set(kent) | set(boericke)
    pairs = [(kent.get(n, 0) / GRADE_MAX["KENT"], boericke.get(n, 0) / GRADE_MAX["BOERICKE_REP"]) for n in names]
    top = sum(max(pair) for pair in pairs)
    return sum(min(pair) for pair in pairs) / top if top else 0.0


def kent_in_scope(rubrics: List[dict], conditions: dict, depth: Optional[int]):
    """[(condition, rubric)] in book order, each rubric once, and the scope names that Kent does not have."""
    by_heading = defaultdict(list)
    for rubric in rubrics:
        by_heading[rubric["chapter"], rubric["main_key"]].append(rubric)
    chosen, seen, missing = [], set(), []
    for condition, config in conditions.items():
        limit = config["max_depth"] if depth is None else min(depth, config["max_depth"])
        for chapter, headings in config["kent"].items():
            for heading in headings:
                rows = by_heading.get((chapter, heading), [])
                if not rows:
                    missing.append(f"{chapter} > {heading}")
                    continue
                for row in rows:
                    if int(row["depth"]) - 1 <= limit and row["rubric_key"] not in seen:
                        seen.add(row["rubric_key"])
                        chosen.append((condition, row))
    return chosen, missing


def boericke_pool(rubrics: List[dict], block: dict) -> List[dict]:
    """Every Boericke rubric inside the sections or headings that a condition names."""
    children, by_section = defaultdict(list), defaultdict(list)
    for rubric in rubrics:
        by_section[rubric["chapter"]].append(rubric)
        children[rubric["parent_key"]].append(rubric)
    pool, unknown = {}, []
    for section, headings in block.items():
        if headings == "all":
            pool.update((row["rubric_key"], row) for row in by_section[section])
            continue
        for heading in headings:
            waiting = [row for row in by_section[section] if row["name"] == heading]
            if not waiting:
                unknown.append(f"{section}: {heading}")
            while waiting:
                row = waiting.pop()
                pool[row["rubric_key"]] = row
                waiting += children[row["rubric_key"]]
    if unknown:
        raise ValueError("Boericke headings not found: " + ", ".join(unknown))
    return sorted(pool.values(), key=lambda row: (row["chapter"], int(row["sort_order"]), row["rubric_key"]))


def suggest(kent: dict, pool: List[dict], remedies: Dict[str, dict], words: Words, limit: int = SUGGESTIONS) -> List[dict]:
    kent_words, kent_remedies = words(kent["path"]), remedies[kent["rubric_key"]]
    ranked = []
    for row in pool:
        lexical = word_similarity(kent_words, words(row["path"]))
        overlap = remedy_similarity(kent_remedies, remedies[row["rubric_key"]])
        ranked.append({"key": row["rubric_key"], "score": round((lexical + overlap) / 2, 4),
                       "words": round(lexical, 4), "remedies": round(overlap, 4)})
    ranked.sort(key=lambda item: (-item["score"], item["key"]))
    return ranked[:limit]


def load_remedies(keys: set) -> Dict[str, Dict[str, int]]:
    """{rubric_key: {shared remedy name: grade}} for both books."""
    # Same rule as the loader: printed forms are compared without dots and spaces ("Puls" is "Puls.").
    held = {row["alias_norm"] for row in read_csv(CURATED / "boericke_alias_exclusions.csv") if row["source_code"] == "BOERICKE_REP"}
    names = {row["alias_norm"]: row["canonical_abbrev"] for row in read_csv(PROCESSED / "boericke_alias_resolutions.csv")
             if row["source_code"] == "BOERICKE_REP" and row["alias_norm"] not in held}
    result = defaultdict(dict)
    for book, translate in (("kent", None), ("boericke_rep", names)):
        for row in read_csv(PROCESSED / book / "rubric_remedies.csv"):
            if row["rubric_key"] not in keys:
                continue
            name = row["remedy_abbrev"] if translate is None else translate.get(alias_norm(row["remedy_abbrev"]))
            if name:
                grades = result[row["rubric_key"]]
                grades[name] = max(int(row["grade"]), grades.get(name, 0))
    return result


def build(depth: Optional[int]) -> dict:
    conditions = read_yaml(CURATED / "concordance_scope.yaml")["conditions"]
    kent = select_kent(read_csv(PROCESSED / "kent" / "rubrics.csv"), read_yaml(CURATED / "kent_scope.yaml"))
    boericke = select_boericke(read_csv(PROCESSED / "boericke_rep" / "rubrics.csv"), read_yaml(CURATED / "boericke_scope.yaml"))
    chosen, missing = kent_in_scope(kent, conditions, depth)

    counts = {condition: sum(name == condition for name, _ in chosen) for condition in conditions}
    for condition, count in counts.items():
        print(f"{condition:26}{count:6}")
    print(f"{'total':26}{len(chosen):6}")
    for name in missing:
        print(f"WARNING: not a main heading in Kent, so skipped: {name}")
    if len(chosen) > MAX_KENT_RUBRICS:
        raise ScopeTooLarge(f"{len(chosen)} Kent rubrics is over the limit of {MAX_KENT_RUBRICS}. "
                            "Trim the scope with the doctor, or use --depth 0 for main headings only.")

    pools = {condition: boericke_pool(boericke, config["boericke"]) for condition, config in conditions.items()}
    keys = {row["rubric_key"] for _, row in chosen} | {row["rubric_key"] for pool in pools.values() for row in pool}
    remedies = load_remedies(keys)
    words = Words(read_yaml(Path(__file__).with_name("synonyms.yaml")))
    # A heading that lists no remedies has no evidence to share, so it is never suggested or asked about.
    pools = {condition: [row for row in pool if remedies.get(row["rubric_key"])] for condition, pool in pools.items()}
    empty = [row["path"] for _, row in chosen if not remedies.get(row["rubric_key"])]
    for path in empty:
        print(f"Skipped, lists no remedies: {path}")

    entries = [{"key": row["rubric_key"], "path": row["path"], "condition": condition,
                "suggestions": suggest(row, pools[condition], remedies, words)}
               for condition, row in chosen if remedies.get(row["rubric_key"])]
    names = sorted({name for key in keys for name in remedies.get(key, {})}, key=lambda name: (name.lower(), name))
    number = {name: i for i, name in enumerate(names)}

    def packed(key: str) -> List[int]:
        return [value for name, grade in sorted(remedies[key].items(), key=lambda item: number[item[0]])
                for value in (number[name], grade)]

    used = {row["rubric_key"]: row["path"] for pool in pools.values() for row in pool}
    return {
        "remedies": names, "entries": entries,
        "kent": {entry["key"]: packed(entry["key"]) for entry in entries},
        "boericke": {key: {"path": path, "remedies": packed(key)} for key, path in used.items()},
        "pools": {condition: [row["rubric_key"] for row in pool] for condition, pool in pools.items()},
        "skipped": {"not_found": missing, "no_remedies": empty},
    }


def render_page(data: dict) -> str:
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).replace("<", "\\u003c")
    page = PAGE.read_text(encoding="utf-8")
    if page.count("__REVIEW_DATA__") != 1:
        raise ValueError("review_page.html must contain __REVIEW_DATA__ exactly once")
    return page.replace("__REVIEW_DATA__", text)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--depth", type=int, choices=range(0, 7),
                        help="lower max_depth for every condition; 0 = main headings only")
    args = parser.parse_args(argv)
    try:
        data = build(args.depth)
    except ScopeTooLarge as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 1
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "candidates.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["condition", "kent_key", "rank", "boericke_key", "score", "words", "remedies"])
        for entry in data["entries"]:
            for rank, item in enumerate(entry["suggestions"], 1):
                writer.writerow([entry["condition"], entry["key"], rank, item["key"], item["score"], item["words"], item["remedies"]])
    (OUTPUT / "review.html").write_text(render_page(data), encoding="utf-8")
    print(f"Wrote {len(data['entries'])} entries to {OUTPUT.relative_to(ROOT)}/review.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
