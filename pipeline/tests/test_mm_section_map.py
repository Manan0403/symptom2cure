"""Checks for the generated (not curated) Materia Medica section-map draft."""

from __future__ import annotations

import csv

from pipeline.normalize.mm_section_map import build_rows, render, write


def test_every_printed_heading_gets_a_reviewable_candidate():
    rows = build_rows({"Mind": 100, "Back and extremities": 4, "Nervous System": 1})
    assert {row["printed_heading"] for row in rows} == {
        "Mind", "Back and extremities", "Nervous System"}
    assert rows[0]["candidate_section_key"] in {"mind", "back_extremities", "other"}
    assert any(row["candidate_section_key"] == "other" and row["review_status"] == "review_required"
               for row in rows)


def test_report_calculates_share_assigned_to_other():
    rows = build_rows({"Mind": 99, "Nerves": 1})
    assert "Proposed as `other`: **1** (1.00%)" in render(rows)


def test_write_creates_processed_review_only(tmp_path):
    destination = tmp_path / "mm_section_map_review.csv"
    rows = build_rows({"Mind": 2, "Dose": 1})
    write(rows, destination)
    with destination.open(newline="", encoding="utf-8") as handle:
        written = list(csv.DictReader(handle))
    assert len(written) == 2
    assert (tmp_path / "mm_section_map_report.md").exists()
    assert not (tmp_path / "mm_section_map.csv").exists()
