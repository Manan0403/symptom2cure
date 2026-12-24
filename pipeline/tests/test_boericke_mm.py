"""Offline tests for the Boericke Materia Medica monograph parser (P3.1)."""

from __future__ import annotations

import csv
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.parsers import boericke_mm as parser  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
REAL_CACHE = ROOT / "data" / "raw" / "homeoint" / "books" / "boericmm"


def parse_fixture(filename):
    monograph, issues, _ = parser.parse_monograph(FIXTURES / filename)
    assert monograph is not None
    assert not issues
    return monograph


def section(monograph, section_key):
    return next(row for row in monograph.sections if row.section_key == section_key)


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attributes = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes.extend(attrs)


def test_acon_title_intro_sections_and_sanitized_emphasis():
    monograph = parse_fixture("boericke_mm_acon_excerpt.html")
    assert (monograph.remedy_abbrev, monograph.title, monograph.common_name) == (
        "ACON", "ACONITUM NAPELLUS", "Monkshood")
    general = section(monograph, "general")
    assert "fear and anxiety" in general.paragraphs[0][1]
    mind = section(monograph, "mind")
    html, text, search = parser._section_body(mind)
    assert "<em>Great fear, anxiety</em>" in html
    assert "Great fear, anxiety" in text
    assert "great fear" in search
    tags = Tags()
    tags.feed(html)
    assert set(tags.tags) <= {"p", "em", "strong", "br"}
    assert not tags.attributes
    assert all("Copyright" not in text for s in monograph.sections for _, text in s.paragraphs)


def test_back_and_extremities_heading_is_kept_as_one_section():
    monograph = parse_fixture("boericke_mm_irid_met_excerpt.html")
    back = section(monograph, "back_extremities")
    assert back.section_title == "Back and extremities"
    assert "left thigh" in back.paragraphs[0][1]


def test_minor_remedies_remain_inside_relationship_text():
    monograph = parse_fixture("boericke_mm_bar_i_excerpt.html")
    relationship = section(monograph, "relationship")
    text = relationship.paragraphs[0][1]
    html, _, _ = parser._section_body(relationship)
    assert "Acon lycotonum" in text and "Lapis" in text and "Carbo an" in text
    assert "<em>Acon lycotonum</em>" in html
    assert not any("Acon lycotonum" in row.section_title for row in monograph.sections)


def test_separate_anchor_block_is_carried_to_title():
    # Conium's actual anchor is in a separate block before its title; the parser carries it over.
    source = FIXTURES / "boericke_mm_con_m_excerpt.html"
    content = source.read_text(encoding="utf-8").replace(
        '<a name="CON"></a><b>', '<a name="CON"></a></p><p><b>')
    temp = source.parent / "_temporary_conium_fixture.html"
    try:
        temp.write_text(content, encoding="utf-8")
        monograph, issues, _ = parser.parse_monograph(temp)
    finally:
        temp.unlink(missing_ok=True)
    assert monograph and monograph.remedy_abbrev == "CON"
    assert not issues


def test_letter_index_abbreviation_is_fallback_when_anchor_is_absent():
    source = FIXTURES / "boericke_mm_con_m_excerpt.html"
    content = source.read_text(encoding="utf-8").replace('<a name="CON"></a>', '')
    temp = source.parent / "_temporary_conium_fixture.html"
    try:
        temp.write_text(content, encoding="utf-8")
        monograph, issues, _ = parser.parse_monograph(temp, fallback_abbrev="CON")
    finally:
        temp.unlink(missing_ok=True)
    assert monograph and monograph.remedy_abbrev == "CON"
    assert monograph.source_abbrev == "CON"
    assert not issues


def test_outputs_include_searchable_section_columns(tmp_path):
    monographs = [parse_fixture(name) for name in [
        "boericke_mm_acon_excerpt.html", "boericke_mm_irid_met_excerpt.html",
        "boericke_mm_bar_i_excerpt.html", "boericke_mm_con_m_excerpt.html"]]
    result = parser.ParseResult(monographs, {}, Counter())
    parser.write_outputs(result, tmp_path)
    with (tmp_path / "monographs.csv").open(newline="", encoding="utf-8") as handle:
        monograph_rows = list(csv.DictReader(handle))
    with (tmp_path / "sections.csv").open(newline="", encoding="utf-8") as handle:
        section_rows = list(csv.DictReader(handle))
    assert len(monograph_rows) == 4
    assert "source_abbrev" in monograph_rows[0]
    assert {"body_html", "body_text", "search_text", "section_key"} <= set(section_rows[0])
    assert (tmp_path / "report.md").exists()


@pytest.mark.skipif(not REAL_CACHE.exists(), reason="Boericke MM source cache is not present")
def test_all_688_cached_monographs_parse_with_titles_and_abbreviations():
    result = parser.parse(REAL_CACHE)
    assert len(result.monographs) == 688
    assert not result.issues.get("missing_title")
    assert not result.issues.get("missing_abbreviation_anchor")
    assert not result.issues.get("empty_monograph")
    abies = next(row for row in result.monographs if row.source_path == "a/abies-c.htm")
    assert abies.remedy_abbrev == "ABIES_C"  # Page anchor used internally by the HTML.
    assert abies.source_abbrev == "ABIES-C"   # Printed book key used in the reviewed alias table.
    juniper = next(row for row in result.monographs if row.source_path == "j/juni-c.htm")
    justicia = next(row for row in result.monographs if row.source_path == "j/just.htm")
    assert juniper.title == "JUNIPERUS COMMUNIS"
    assert justicia.title == "JUSTICIA ADHATODA"
    assert len({row.title for row in result.monographs}) == 688
    # The source repeats two abbreviation anchors; preserve and report those collisions.
    assert len(result.issues.get("duplicate_abbreviation", [])) == 2
