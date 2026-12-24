"""Tests for pipeline/parsers/kent_repertory.py.

1. Synthetic pages that reproduce the quirks of the homeoint.org HTML (no copyrighted text).
2. A regression test against the team's legacy CSVs, run only where the real pages have been
   downloaded (python3 pipeline/fetch/homeoint.py) — skipped elsewhere, e.g. in CI.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.normalize.remedy_names import alias_norm  # noqa: E402
from pipeline.parsers import kent_repertory as k  # noqa: E402

RED = '<b><font COLOR="#ff0000">{}</b></font>'
BLUE = '<i><font COLOR="#0000ff">{}</font></i>'


def header(chapter, page, context, first=False):
    nav = '<p><a HREF="../kentrep/index.htm">KENT</a></p>\n' if first else ""
    return (f'{nav}<b><font COLOR="#ff0000"><p>---------- </b></font></p>\n'
            f'<p><a HREF="x.htm">{chapter}</a><b><font COLOR="#ff0000"> <a NAME="P{page}">p. {page}</a></p>\n'
            f'<p>{context}</p>\n<p>----------</p></b></font>\n')


def page_file(body):
    return ("<html><head><title>KENT0000</title></head><body><dir><dir>\n" + body +
            "\n<p>Copyright © 1998 MEDI-T</p></dir></dir></body></html>")


REMEDY_LIST = page_file(
    "<p>Acon.---------- Aconitum Napellus</p><p>Bell.---------- Belladonna</p>"
    "<p>Calc.---------- Calcarea Carbonica</p><p>Coc-c.---------- Coccus Cacti</p>"
    "<p>Cocc.---------- Cocculus Indicus</p><p>Puls.---------- Pulsatilla</p>"
    "<p>Æsc.---------- Æsculus Hippocastanum</p>")

# file kent0000: pages 1-5 (page 5 is repeated in kent0005 and must be read only once)
KENT0000 = page_file(
    header("HEARING", 1, "HEARING", first=True)
    + "<p>HEARING</p>\n"
    + f"<p>ACUTE : {RED.format('Acon.')}, {BLUE.format('bell.')}, calc.</p><dir>\n"
    + f"<p>morning : {BLUE.format('Puls.')}</p><dir>\n<p>bed, in : Coc-c., cocc.</p></dir>\n"
    + "<p>noises, to (See Noises) (See, Sensitive, under Generalities) : Acon.</p></dir>\n"
    + header("HEARING", 2, "ACUTE, noises")
    # main rubric wrongly nested one level deep (missing </dir>)
    + "<dir><p>ILLUSIONS : æsc.</p>\n"
    # level skipped: child written two levels deeper than its parent
    + "<dir><dir><p>of voices : Calc., unknown-x.</p></dir></dir></dir>\n"
    + "<p>IMPAIRED : Bell.</p><dir>\n<p>Sides : Calc.</p><dir>\n<p>right : Acon.</p></dir>\n"
    # location written inside the previous location (source omission)
    + "<p>Temples : Puls.</p></dir>\n"
    + header("HEARING", 5, "IMPAIRED")
    + "<p>LOST : Calc.</p>\n")

KENT0005 = page_file(
    header("HEARING", 5, "IMPAIRED", first=True)
    + "<p>LOST : Calc.</p>\n"                       # page 5 again — must NOT be duplicated
    + header("NOSE", 6, "NOSE")
    + "<p>NOSE</p>\n"
    + f"<p>NOSE : {RED.format('Bell.')}</p>\n"     # chapter-wide rubric -> remedies on the chapter
    + "<p>CORYZA : Puls.</p>\n")


@pytest.fixture()
def raw(tmp_path):
    (tmp_path / "kentrep").mkdir()
    (tmp_path / "kentrep1").mkdir()
    (tmp_path / "kentrep" / "kentreme.htm").write_bytes(REMEDY_LIST.encode("windows-1252"))
    (tmp_path / "kentrep" / "kent0000.htm").write_bytes(KENT0000.encode("windows-1252"))
    (tmp_path / "kentrep1" / "kent0005.htm").write_bytes(KENT0005.encode("windows-1252"))
    return tmp_path


@pytest.fixture()
def result(raw):
    return k.parse(raw, curated=[])


def by_path(res):
    return {r.path: r for r in res.rubrics}


def test_remedy_list(result):
    assert ("Acon.", "Aconitum Napellus") in result.remedies
    assert ("Æsc.", "Æsculus Hippocastanum") in result.remedies


def test_grades_from_colour_and_case_insensitive_remedies(result):
    acute = by_path(result)["HEARING > ACUTE"]
    assert acute.remedies == [("Acon.", 3), ("Bell.", 2), ("Calc.", 1)]
    assert acute.depth == 1 and acute.main_key == "ACUTE"


def test_hierarchy_and_similar_abbreviations(result):
    rub = by_path(result)["HEARING > ACUTE > morning > bed, in"]
    assert rub.depth == 3
    assert rub.remedies == [("Coc-c.", 1), ("Cocc.", 1)]      # Coccus cacti ≠ Cocculus


def test_all_see_also_references_are_split_off(result):
    rub = by_path(result)["HEARING > ACUTE > noises, to"]
    assert rub.see_also == "See Noises; See, Sensitive, under Generalities"


def test_main_rubric_nested_too_deep_is_lifted(result):
    p = by_path(result)
    assert "HEARING > ILLUSIONS" in p and p["HEARING > ILLUSIONS"].depth == 1
    assert p["HEARING > ILLUSIONS"].remedies == [("Æsc.", 1)]
    assert any("ILLUSIONS" in i for i in result.issues["forced_main"])


def test_skipped_level_attaches_to_nearest_parent(result):
    rub = by_path(result)["HEARING > ILLUSIONS > of voices"]
    assert rub.depth == 2
    assert result.unresolved["unknown-x."] == 1


def test_location_is_not_filed_inside_another_location(result):
    p = by_path(result)
    assert "HEARING > IMPAIRED > Temples" in p
    assert "HEARING > IMPAIRED > Sides > Temples" not in p
    assert "HEARING > IMPAIRED > Sides > right" in p


def test_repeated_page_is_read_once(result):
    assert sum(1 for r in result.rubrics if r.path == "HEARING > LOST") == 1
    assert not result.issues["duplicate_path"]


def test_chapter_root_carries_chapter_wide_remedies(result):
    p = by_path(result)
    assert p["NOSE"].depth == 0 and p["NOSE"].parent_key is None
    assert p["NOSE"].remedies == [("Bell.", 3)]
    assert p["NOSE > CORYZA"].parent_key == "KENT|NOSE"
    assert "NOSE > NOSE" not in p


def test_keys_are_stable_and_unique(result):
    keys = [r.key for r in result.rubrics]
    assert len(keys) == len(set(keys))
    assert "KENT|HEARING>ACUTE>morning>bed, in" in keys


def test_curated_alias_resolves_and_can_add_remedy(raw):
    res = k.parse(raw, curated=[{"source_code": "KENT", "alias": "unknown-x.",
                                 "canonical_abbrev": "Unk.", "full_name": "Unknownia"}])
    assert ("Unk.", "Unknownia") in res.remedies
    assert by_path(res)["HEARING > ILLUSIONS > of voices"].remedies == [("Calc.", 1), ("Unk.", 1)]
    assert not res.unresolved


def test_outputs_written(result, tmp_path):
    out = tmp_path / "out"
    k.write_outputs(result, out)
    rows = list(csv.DictReader((out / "unresolved_remedies.csv").open(encoding="utf-8")))
    assert rows[0]["alias"] == "unknown-x." and rows[0]["occurrences"] == "1"
    assert (out / "rubrics.csv").exists() and (out / "report.md").exists()


# ---------------------------------------------------------------- real data (optional)

REAL = ROOT / "data" / "raw" / "homeoint" / "books" / "kentrep" / "kentreme.htm"


@pytest.mark.skipif(not REAL.exists(), reason="Kent pages not downloaded on this machine")
def test_matches_legacy_csv_on_the_four_legacy_chapters():
    """P1.3 acceptance: same rubrics and grades as the team's earlier extraction (inverted grades)."""
    res = k.parse(curated=[])
    chapters = {"HEARING", "COUGH", "CHILL", "FEVER"}
    ours = {r.path: dict((alias_norm(a), g) for a, g in r.remedies)
            for r in res.rubrics if r.chapter in chapters}

    leg = {r["rubric_id"]: r for r in csv.DictReader((ROOT / "data" / "legacy" / "rubrics_rows.csv").open(encoding="utf-8"))}
    rem = {r["remedy_id"]: r["abbreviation"]
           for r in csv.DictReader((ROOT / "data" / "legacy" / "remedies_rows.csv").open(encoding="utf-8"))}

    def path(i):
        parts = []
        while i:
            parts.append(leg[i]["name"])
            i = leg[i]["parent_id"].split(".")[0] if leg[i]["parent_id"] else None
        return " > ".join(reversed(parts))

    legacy = defaultdict(dict)
    for i in leg:
        legacy[path(i)]
    for m in csv.DictReader((ROOT / "data" / "legacy" / "rubric_remedies_rows-v2.csv").open(encoding="utf-8")):
        if m["rubric_id"] in leg:
            legacy[path(m["rubric_id"])][alias_norm(rem[m["remedy_id"]])] = 4 - int(m["grade"])

    shared = set(ours) & set(legacy)
    assert len(shared) >= 0.998 * len(legacy)          # 2,849 of 2,852 on 29 Oct 2026
    links = same = 0
    for p in shared:
        for remedy, grade in legacy[p].items():
            links += 1
            if ours[p].get(remedy) == grade:
                same += 1
    assert same >= 0.999 * links                       # 23,089 identical; known legacy errors only
    grade_diffs = [(p, r) for p in shared for r in set(legacy[p]) & set(ours[p])
                   if legacy[p][r] != ours[p][r]]
    assert grade_diffs == []
