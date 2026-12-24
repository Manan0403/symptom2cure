"""Offline parser checks using small source-format excerpts, never network requests."""

from __future__ import annotations

import csv
import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.parsers import boericke_repertory as parser  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
REAL_CACHE = ROOT / "data" / "raw" / "homeoint" / "books4" / "boerirep"


def fixture_parse(tmp_path):
    shutil.copy(FIXTURES / "boericke_ears_excerpt.html", tmp_path / "ears.htm")
    shutil.copy(FIXTURES / "boericke_head_modalities_excerpt.html", tmp_path / "head.htm")
    return parser.parse(tmp_path)


def test_ears_fixture_hierarchy_grades_and_anchor(tmp_path):
    result = fixture_parse(tmp_path)
    by_name = {(row.chapter, row.name): row for row in result.rubrics}

    torpor = by_name[("ears", "Torpor")]
    assert torpor.depth == 2
    assert torpor.main_key == "AUDITORY NERVE"
    assert torpor.remedies == [("Chenop.", 1)]

    eruptions = by_name[("ears", "Eruptions")]
    assert eruptions.remedies == [("Ant c.", 2), ("Bar. c.", 1)]
    eczema = by_name[("ears", "Eczema around")]
    assert eczema.source_anchor == "auricleeczema"
    assert eczema.remedies == [("Ars.", 2), ("Arundo.", 1)]
    assert result.level_counts == Counter({1: 3, 2: 5, 3: 5, 4: 6, 5: 2})
    assert not result.issues.get("duplicate_path")


def test_head_modalities_fixture_preserves_five_levels(tmp_path):
    result = fixture_parse(tmp_path)
    backward = next(row for row in result.rubrics if row.chapter == "head" and row.name == "Backward")
    assert backward.depth == 5
    assert backward.path == "HEAD > HEADACHE > Modalities > Aggravation > Bending head > Backward"
    assert backward.remedies == [("Glon.", 1)]
    assert backward.main_key == "HEADACHE"


def test_continuation_pages_are_one_section_in_source_order(tmp_path):
    (tmp_path / "respiratory.htm").write_text(
        '<font size="4" color="#ff0000"><b><p>COUGH</font></b> -- Acon.</p>', encoding="utf-8")
    (tmp_path / "respiratory2.htm").write_text(
        '<font size="4" color="#ff0000"><b><p>LARYNX</font></b> -- Bell.</p>', encoding="utf-8")
    (tmp_path / "respiratory3.htm").write_text(
        '<font size="4" color="#ff0000"><b><p>LUNGS</font></b> -- Phos.</p>', encoding="utf-8")

    result = parser.parse(tmp_path)
    rows = [row for row in result.rubrics if row.depth == 1]
    assert [row.name for row in rows] == ["COUGH", "LARYNX", "LUNGS"]
    assert {row.chapter for row in rows} == {"respiratory"}
    assert result.source_pages == ["respiratory.htm", "respiratory2.htm", "respiratory3.htm"]


def test_fixture_outputs_have_loader_columns(tmp_path):
    result = fixture_parse(tmp_path)
    out = tmp_path / "out"
    parser.write_outputs(result, out)
    with (out / "rubrics.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert {"chapter", "main_key", "rubric_key", "source_anchor"} <= set(rows[0])
    assert (out / "rubric_remedies.csv").exists()
    assert (out / "report.md").exists()


@pytest.mark.skipif(not REAL_CACHE.exists(), reason="Boericke source cache is not present")
def test_real_source_heading_counts_and_continuations():
    result = parser.parse(REAL_CACHE)
    assert len(result.source_pages) == 31
    for level, expected in parser.EXPECTED_LEVEL_COUNTS.items():
        assert abs(result.level_counts[level] - expected) <= expected * 0.05
    names = {row.name for row in result.rubrics}
    assert {"COUGH", "LARYNX", "LUNGS"} <= names
