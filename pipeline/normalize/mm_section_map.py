"""Draft the MM printed-heading to canonical section map for BHMS review (Plan task P3.2)."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_FILE = REPO_ROOT / "data" / "processed" / "mm_section_map_review.csv"
sys.path.insert(0, str(REPO_ROOT))
from pipeline.parsers.boericke_mm import SECTION_KEYS, parse  # noqa: E402


def build_rows(heading_counts) -> List[dict]:
    rows = []
    for title, count in sorted(heading_counts.items(), key=lambda item: item[0].casefold()):
        key = SECTION_KEYS.get(" ".join(title.lower().split()), "other")
        rows.append({"printed_heading": title, "candidate_section_key": key,
                     "occurrences": count,
                     "review_status": "review_required" if key == "other" else "confirm_mapping"})
    return rows


def render(rows: List[dict]) -> str:
    total = sum(row["occurrences"] for row in rows)
    other = sum(row["occurrences"] for row in rows if row["candidate_section_key"] == "other")
    ratio = 100 * other / total if total else 0
    return ("# Materia Medica section-map review\n\n"
            f"- Printed heading variants: **{len(rows)}**\n"
            f"- Heading occurrences: **{total}**\n"
            f"- Proposed as `other`: **{other}** ({ratio:.2f}%)\n"
            "- Review file: `data/processed/mm_section_map_review.csv`\n\n"
            "This is a candidate map. Confirm or change the values before copying approved rows to "
            "`data/curated/mm_section_map.csv`.\n")


def write(rows: List[dict], out_file: Path = OUT_FILE) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    fields = ["printed_heading", "candidate_section_key", "occurrences", "review_status"]
    with out_file.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    out_file.with_name("mm_section_map_report.md").write_text(render(rows), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=OUT_FILE)
    args = ap.parse_args(argv)
    result = parse()
    rows = build_rows(result.heading_counts)
    write(rows, args.output)
    print(render(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
