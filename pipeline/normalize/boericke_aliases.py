"""Build Boericke remedy-alias resolutions and a doctor review file (Plan task P2.2).

Exact normalized-abbreviation matches, exact full-name matches, and the four explicit plan
examples are deterministic. All other matches remain candidates for the BHMS reviewer; this
module never edits data/curated/.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from rapidfuzz import fuzz, process
except ImportError:  # Local/offline runs still produce review candidates.
    fuzz = process = None

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_MM_REMEDIES = REPO_ROOT / "data" / "raw" / "homeoint" / "books" / "boericmm" / "remedies.htm"
KENT_REMEDIES = REPO_ROOT / "data" / "processed" / "kent" / "remedies.csv"
BOERICKE_REP_LINKS = REPO_ROOT / "data" / "processed" / "boericke_rep" / "rubric_remedies.csv"
CURATED_ALIASES = REPO_ROOT / "data" / "curated" / "remedy_aliases.csv"
OUT_DIR = REPO_ROOT / "data" / "processed"

sys.path.insert(0, str(REPO_ROOT))
from pipeline.normalize.remedy_names import alias_norm, fold  # noqa: E402

# These four mappings are stated explicitly in the approved P2.2 task. Other ambiguous mappings
# must be reviewed by the BHMS doctor and entered in the curated alias file.
PLAN_EXAMPLES = {
    "calc-c": "Calc.",
    "cal-c": "Calc.",
    "rhus-t": "Rhus-t.",
    "nux-v": "Nux-v.",
}


def full_name_norm(value: str) -> str:
    value = fold(value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def full_name_keys(value: str) -> set[str]:
    """Include the principal name and separately printed synonyms as exact-name keys."""
    keys = {full_name_norm(re.sub(r"\([^)]*\)", "", value))}
    for group in re.findall(r"\(([^)]*)\)", value):
        keys.update(full_name_norm(part) for part in re.split(r"\s+[-;/]\s+", group))
    return {key for key in keys if key}


def proposed_canonical_abbrev(source_abbrev: str) -> str:
    """Format the source abbreviation as a reviewer proposal; never treat it as approved."""
    value = source_abbrev.strip().rstrip(".").lower()
    return value[:1].upper() + value[1:] + "." if value else ""


@dataclass(frozen=True)
class SourceRemedy:
    source_code: str
    alias: str
    occurrences: int = 1
    full_name: str = ""


class _RemedyLines(HTMLParser):
    """Read the abbreviation → name entries separated by <br> in remedies.htm."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines: List[str] = []
        self.parts: List[str] = []
        self.in_title = False

    def _flush(self):
        text = re.sub(r"\s+", " ", "".join(self.parts)).strip()
        if text:
            self.lines.append(text)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        elif tag in ("br", "p"):
            self._flush()

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "p":
            self._flush()

    def handle_data(self, data):
        if not self.in_title:
            self.parts.append(data)


def parse_boericke_mm_remedies(path: Path = RAW_MM_REMEDIES) -> List[SourceRemedy]:
    parser = _RemedyLines()
    parser.feed(path.read_bytes().decode("windows-1252", errors="replace"))
    parser.close()
    parser._flush()
    rows = []
    for line in parser.lines:
        match = re.match(r"^(.+?)\s*-{2,}>\s*(.+)$", line)
        if not match:
            continue
        abbrev, name = match.group(1).strip(), match.group(2).strip()
        # The title/navigation paragraphs are not entries; require the right-side name to be
        # alphabetic and keep its printed synonyms for review, while exact matching folds them.
        if not re.search(r"[A-Za-zÀ-ÿ]", name):
            continue
        rows.append(SourceRemedy("BOERICKE_MM", abbrev, full_name=name))
    if not rows:
        raise ValueError(f"No remedy entries parsed from {path}")
    return rows


def read_csv(path: Path) -> List[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def collect_sources() -> List[SourceRemedy]:
    counts = Counter()
    for row in read_csv(BOERICKE_REP_LINKS):
        counts[row["remedy_abbrev"].strip()] += 1
    sources = [SourceRemedy("BOERICKE_REP", alias, count) for alias, count in counts.items()]
    sources.extend(parse_boericke_mm_remedies())
    return sources


def load_curated(path: Path = CURATED_ALIASES) -> Dict[Tuple[str, str], str]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        return {(r["source_code"].strip(), alias_norm(r["alias"])): r["canonical_abbrev"].strip()
                for r in csv.DictReader(handle)
                if r.get("source_code") and r.get("alias") and r.get("canonical_abbrev")}


def top_suggestions(alias: str, kent_rows: List[dict], limit: int = 3) -> List[Tuple[str, int]]:
    choices = []
    for row in kent_rows:
        canonical = row["canonical_abbrev"].strip()
        choices.append((alias_norm(canonical), canonical))
        name_key = full_name_norm(row["full_name"])
        if name_key:
            choices.append((name_key, canonical))
    best: Dict[str, int] = {}
    query = alias_norm(alias)
    if process is not None:
        matches = process.extract(query, [key for key, _ in choices], scorer=fuzz.WRatio, limit=30)
        for _key, score, index in matches:
            # RapidFuzz's third tuple value is the original list index, preserving collisions.
            canonical = choices[index][1]
            best[canonical] = max(best.get(canonical, 0), round(score))
    else:
        for key, canonical in choices:
            score = round(SequenceMatcher(None, query, key).ratio() * 100)
            best[canonical] = max(best.get(canonical, 0), score)
    return sorted(best.items(), key=lambda item: (-item[1], item[0]))[:limit]


def resolve_sources(sources: List[SourceRemedy], kent_rows: List[dict],
                    curated: Optional[Dict[Tuple[str, str], str]] = None
                    ) -> Tuple[List[dict], List[dict], List[dict]]:
    curated = load_curated() if curated is None else curated
    kent_abbrev: Dict[str, set] = defaultdict(set)
    kent_names: Dict[str, set] = defaultdict(set)
    for row in kent_rows:
        canonical = row["canonical_abbrev"].strip()
        kent_abbrev[alias_norm(canonical)].add(canonical)
        for name_key in full_name_keys(row["full_name"]):
            kent_names[name_key].add(canonical)

    mm_by_alias: Dict[str, List[SourceRemedy]] = defaultdict(list)
    for row in sources:
        if row.source_code == "BOERICKE_MM":
            mm_by_alias[alias_norm(row.alias)].append(row)

    resolutions, review, new_remedies = [], [], []
    for source in sources:
        normalized = alias_norm(source.alias)
        curated_canonical = (curated.get((source.source_code, normalized))
                             or curated.get(("ANY", normalized)))
        candidates = kent_abbrev.get(normalized, set())
        match_method = "normalized_abbreviation" if len(candidates) == 1 else ""
        if curated_canonical:
            candidates = {curated_canonical}
            match_method = "curated"
        if not candidates and normalized in PLAN_EXAMPLES:
            candidates = {PLAN_EXAMPLES[normalized]}
            match_method = "plan_example"
        if not candidates and source.full_name:
            candidates = set().union(*(kent_names.get(name_key, set())
                                       for name_key in full_name_keys(source.full_name)))
            if len(candidates) == 1:
                match_method = "exact_full_name"
        if not candidates and source.source_code == "BOERICKE_REP":
            linked_mm = mm_by_alias.get(normalized, [])
            names = set().union(*(full_name_keys(row.full_name) for row in linked_mm if row.full_name))
            by_name = set().union(*(kent_names.get(name, set()) for name in names)) if names else set()
            if len(by_name) == 1:
                candidates = by_name
                match_method = "boericke_mm_full_name"

        canonical = next(iter(candidates)) if len(candidates) == 1 else ""
        if canonical:
            resolutions.append({"source_code": source.source_code, "alias": source.alias,
                                "alias_norm": normalized, "canonical_abbrev": canonical,
                                "occurrences": source.occurrences, "full_name": source.full_name,
                                "match_method": match_method})
            continue

        suggestions = top_suggestions(source.alias, kent_rows)
        row = {"source_code": source.source_code, "alias": source.alias,
               "alias_norm": normalized, "occurrences": source.occurrences,
               "full_name": source.full_name, "review_reason":
               "ambiguous normalized match" if len(candidates) > 1 else "unresolved; suggestions only"}
        for rank in range(1, 4):
            abbrev, score = suggestions[rank - 1] if len(suggestions) >= rank else ("", "")
            row[f"suggestion_{rank}"] = abbrev
            row[f"score_{rank}"] = score
        review.append(row)
        if source.source_code == "BOERICKE_MM" and not candidates:
            new_remedies.append({"source_code": source.source_code, "source_abbrev": source.alias,
                                 "candidate_canonical_abbrev": proposed_canonical_abbrev(source.alias),
                                 "full_name": source.full_name, "suggestion_1": row["suggestion_1"],
                                 "suggestion_2": row["suggestion_2"], "suggestion_3": row["suggestion_3"],
                                 "decision": "review_required"})
    return resolutions, review, new_remedies


def _write_csv(path: Path, fieldnames: List[str], rows: List[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_doctor_review(alias_rows: List[dict], new_remedy_rows: List[dict]) -> List[dict]:
    """Combine unresolved aliases and new-remedy proposals in one decision sheet."""
    combined = []
    for row in alias_rows:
        combined.append({
            "review_type": "alias_match",
            "source_code": row["source_code"],
            "source_alias": row["alias"],
            "normalized_alias": row["alias_norm"],
            "occurrences": row["occurrences"],
            "full_name": row["full_name"],
            "candidate_canonical_abbrev": "",
            "suggestion_1": row["suggestion_1"], "score_1": row["score_1"],
            "suggestion_2": row["suggestion_2"], "score_2": row["score_2"],
            "suggestion_3": row["suggestion_3"], "score_3": row["score_3"],
            "review_reason": row["review_reason"],
            "doctor_decision": "", "approved_canonical_abbrev": "",
            "decided_by": "", "note": "",
        })
    for row in new_remedy_rows:
        combined.append({
            "review_type": "new_remedy",
            "source_code": row["source_code"],
            "source_alias": row["source_abbrev"],
            "normalized_alias": alias_norm(row["source_abbrev"]),
            "occurrences": "",
            "full_name": row["full_name"],
            "candidate_canonical_abbrev": row["candidate_canonical_abbrev"],
            "suggestion_1": row["suggestion_1"], "score_1": "",
            "suggestion_2": row["suggestion_2"], "score_2": "",
            "suggestion_3": row["suggestion_3"], "score_3": "",
            "review_reason": "new remedy proposal; confirm canonical identity and abbreviation",
            "doctor_decision": "", "approved_canonical_abbrev": "",
            "decided_by": "", "note": "",
        })
    return combined


def generate(out_dir: Path = OUT_DIR) -> dict:
    kent_rows = read_csv(KENT_REMEDIES)
    sources = collect_sources()
    resolutions, review, new_remedies = resolve_sources(sources, kent_rows)
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(out_dir / "boericke_alias_resolutions.csv",
               ["source_code", "alias", "alias_norm", "canonical_abbrev", "occurrences",
                "full_name", "match_method"], resolutions)
    review_fields = ["source_code", "alias", "alias_norm", "occurrences", "full_name", "review_reason",
                     "suggestion_1", "score_1", "suggestion_2", "score_2", "suggestion_3", "score_3"]
    _write_csv(out_dir / "alias_review.csv", review_fields, review)
    _write_csv(out_dir / "boericke_new_remedies_review.csv",
               ["source_code", "source_abbrev", "candidate_canonical_abbrev", "full_name",
                "suggestion_1", "suggestion_2",
                "suggestion_3", "decision"], new_remedies)
    doctor_rows = build_doctor_review(review, new_remedies)
    _write_csv(out_dir / "boericke_alias_review_for_doctor.csv",
               ["review_type", "source_code", "source_alias", "normalized_alias", "occurrences",
                "full_name", "candidate_canonical_abbrev", "suggestion_1", "score_1",
                "suggestion_2", "score_2", "suggestion_3", "score_3", "review_reason",
                "doctor_decision", "approved_canonical_abbrev", "decided_by", "note"], doctor_rows)
    return {"source_aliases": len(sources), "auto_resolved": len(resolutions),
            "review_rows": len(review), "new_remedy_candidates": len(new_remedies),
            "combined_doctor_review_rows": len(doctor_rows)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args(argv)
    stats = generate(args.output_dir)
    for key, value in stats.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
