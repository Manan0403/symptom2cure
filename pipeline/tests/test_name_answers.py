"""Answers of the Boericke name review -> curated files, and the comparison with the database."""
import csv

import pytest

from pipeline.load.boericke_names_to_db import Refused, compare, reverse
from pipeline.normalize.apply_name_answers import COLUMNS, InvalidAnswers, apply, read_answers

KENT = [{"canonical_abbrev": short, "full_name": ""} for short in ("Squil.", "Sulph.", "Aur-m.")]
PAGES = [{"title": "ABRUS PRECATORIUS -- JEQUIRITY", "source_abbrev": "ABR"}]


def answer(key, printed, decision, suggested="", remedy=""):
    return dict(zip(COLUMNS, (key, printed, "Squil.", suggested, decision, remedy, "why", "AI review", "2026-12-26")))


def alias(name, short, full="", source="BOERICKE_REP"):
    return {"source_code": source, "alias": name, "canonical_abbrev": short, "full_name": full, "decided_by": "x", "note": "Approved"}


def test_each_decision():
    before = [alias("Sul", "Squil."), alias("Aur. m.", "Aur-m."), alias("Scilla.", "Squil."), alias("ABR", "Ambr.", "Ambra", "BOERICKE_MM")]
    rows, deferred, new = apply([
        answer("name:sul", "Sul.", "agree", "Sulph."), answer("name:aur-m", "Aur. m.", "unsure"),
        answer("name:calc-mur", "Calc. mur.", "agree", "NEW: Calcarea Muriatica"),
        answer("name:calc-m", "Calc. m.", "other", "", "NEW: Calcarea Muriatica"),
        answer("page:abrus-precatorius", "Abrus Precatorius", "agree", "NEW: Abrus Precatorius")], before, [], KENT, PAGES)
    result = {(row["source_code"], row["alias"]): row for row in rows}
    assert result["BOERICKE_REP", "Sul"]["canonical_abbrev"] == "Sulph."
    assert ("BOERICKE_REP", "Aur. m.") not in result and [row["alias_norm"] for row in deferred] == ["aur-m"]
    assert result["BOERICKE_REP", "Scilla."] == before[2]
    assert new == {"Calc-mur.": "Calcarea Muriatica", "Abr.": "Abrus Precatorius"}
    assert result["BOERICKE_REP", "Calc. m."]["canonical_abbrev"] == "Calc-mur."
    assert result["BOERICKE_MM", "ABR"]["note"].startswith("Approved")  # the loaders create only approved records


@pytest.mark.parametrize("bad, message", [
    (answer("name:sul", "Sal.", "agree", "Sulph."), "does not match"),
    (answer("name:sul", "Sul.", "other", "", "Typo."), "not a known remedy"),
    (answer("name:aur-m", "Aur. m.", "agree", "NEW: Another"), "already belongs"),
    (answer("page:nothing", "Nothing", "agree", "Sulph."), "no such"),
])
def test_wrong_answers_stop_everything(bad, message):
    with pytest.raises(InvalidAnswers, match=message):
        apply([bad], [], [], KENT, PAGES)


@pytest.mark.parametrize("rows, message", [
    ([answer("name:sul", "Sul.", "maybe")], "unknown decision"),
    ([answer("name:sul", "Sul.", "other")], "no remedy"),
    ([answer("name:sul", "Sul.", "keep")] * 2, "twice"),
])
def test_wrong_files_are_refused(tmp_path, rows, message):
    file = tmp_path / "answers.csv"
    with file.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(InvalidAnswers, match=message):
        read_answers(file)


WANT = {"links": {("A", "Sulph."): 2, ("A", "Bell."): 1}, "aliases": {("BOERICKE_REP", "sul"): ("Sul.", "Sulph."), ("BOERICKE_REP", "x"): None},
        "names": {}, "monographs": {}, "printed": {"sul": {"A"}, "x": {"A"}}}
HAVE = {"links": {("A", "Squil."): 2, ("A", "Bell."): 1}, "aliases": {("BOERICKE_REP", "sul"): ("Sul.", "Squil."), ("BOERICKE_REP", "x"): ("X.", "Bell.")},
        "remedies": {"Sulph.": "", "Squil.": "", "Bell.": ""}, "monographs": {}}


def test_only_the_difference_is_changed_and_can_be_reversed():
    change = compare(WANT, HAVE)
    assert change["links"] == [[["A", "Squil."], 2, None], [["A", "Sulph."], None, 2]]
    assert change["aliases"][1] == [["BOERICKE_REP", "x"], ["X.", "Bell."], None]
    assert reverse(change)["links"][0] == [["A", "Squil."], None, 2]


def test_an_unexplained_difference_is_refused():
    with pytest.raises(Refused, match="not explained"):
        compare({**WANT, "links": {**WANT["links"], ("B", "Sulph."): 1}}, HAVE)
