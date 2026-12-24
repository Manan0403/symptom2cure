import csv

import pytest

from pipeline.concordance import generate_candidates as g
from pipeline.concordance import import_links as links

WORDS = g.Words({"ignore": ["of", "the", "in"], "replace": {"headache": "head pain", "hardness of hearing": "hearing impaired"}})


def rubric(key, parent, chapter, name, depth, path, main=None, order=1):
    return {"rubric_key": key, "parent_key": parent, "chapter": chapter, "name": name, "main_key": main or name,
            "depth": str(depth), "path": path, "sort_order": str(order)}


def test_words_use_synonyms_and_ignore_accents():
    assert WORDS("HEADACHE") == WORDS("HEAD > PAIN, in the")
    assert WORDS("Hardness of hearing") == {"hearing", "impaired"}
    assert WORDS("DIARRHŒA") == {"diarrhoea"}


def test_remedy_similarity_scales_the_grades_of_both_books():
    assert g.remedy_similarity({"A.": 3, "B.": 3}, {"A.": 2, "B.": 2}) == 1
    assert g.remedy_similarity({"A.": 3}, {"B.": 2}) == 0
    assert g.remedy_similarity({"A.": 3}, {"A.": 1}) == pytest.approx(0.5)


def test_scope_depth_counts_from_the_main_heading():
    rubrics = [rubric("K1", "", "HEAD", "PAIN", 1, "HEAD > PAIN"), rubric("K2", "K1", "HEAD", "night", 2, "HEAD > PAIN > night", "PAIN"),
               rubric("K3", "K2", "HEAD", "late", 3, "HEAD > PAIN > night > late", "PAIN")]
    scope = {"headache": {"kent": {"HEAD": ["PAIN", "GONE"]}, "max_depth": 1}}
    chosen, missing = g.kent_in_scope(rubrics, scope, None)
    assert [row["rubric_key"] for _, row in chosen] == ["K1", "K2"] and missing == ["HEAD > GONE"]
    assert len(g.kent_in_scope(rubrics, scope, 0)[0]) == 1


def test_pool_takes_a_heading_at_any_level_with_everything_below_it():
    rows = [rubric("B", "", "locomotor", "LOCOMOTOR", 0, "L"), rubric("B1", "B", "locomotor", "LEGS", 1, "L > LEGS"),
            rubric("B2", "B1", "locomotor", "JOINTS", 2, "L > LEGS > JOINTS", order=2), rubric("B3", "B2", "locomotor", "Swelling", 3, "x", order=3)]
    assert [row["rubric_key"] for row in g.boericke_pool(rows, {"locomotor": ["JOINTS"]})] == ["B2", "B3"]
    with pytest.raises(ValueError, match="KNEES"):
        g.boericke_pool(rows, {"locomotor": ["KNEES"]})


def test_suggestions_are_ranked_the_same_way_every_time():
    kent = rubric("K", "", "EAR", "PAIN", 1, "EAR > PAIN")
    pool = [rubric(key, "", "ears", name, 1, f"EAR > {name}") for key, name in (("B3", "NOISE"), ("B2", "PAIN"), ("B1", "NOISE"))]
    remedies = {"K": {"A.": 3}, "B1": {"A.": 1}, "B2": {"A.": 2}, "B3": {"A.": 1}}
    for order in (pool, pool[::-1]):
        assert [item["key"] for item in g.suggest(kent, order, remedies, WORDS)] == ["B2", "B1", "B3"]


def test_page_cannot_be_broken_by_book_text():
    page = g.render_page({"entries": [{"path": "</script><script>alert(1)</script>"}]})
    assert "</script><script>alert" not in page and "\\u003c/script>" in page


def write(path, *rows, columns=links.COLUMNS):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        csv.writer(handle).writerows([columns, *rows])
    return path


GOOD = ["KENT|EAR>PAIN", "BOERICKE_REP|ears>PAIN", "equivalent", "Dr Test", "2026-12-25", 'a "note", with comma']


def test_reviewed_file_is_read(tmp_path):
    rows = links.read_answers(write(tmp_path / "a.csv", GOOD, ["KENT|EAR>X", "", "none", "Dr Test", "2026-12-25", ""]))
    assert rows[0]["note"] == GOOD[5] and rows[1]["relation"] == "none"


@pytest.mark.parametrize("change", [{2: "maybe"}, {0: "BOERICKE_REP|x"}, {1: "KENT|x"}, {1: ""}, {3: " "}, {4: "25/12/2026"}, {2: "none"}])
def test_bad_answers_are_refused(tmp_path, change):
    row = [change.get(i, value) for i, value in enumerate(GOOD)]
    with pytest.raises(links.InvalidFile):
        links.read_answers(write(tmp_path / "a.csv", row))


def test_contradictions_and_repeats_are_refused(tmp_path):
    for extra in (GOOD, [GOOD[0], "", "none", "Dr Test", "2026-12-25", ""]):
        with pytest.raises(links.InvalidFile):
            links.read_answers(write(tmp_path / "a.csv", GOOD, extra))
    with pytest.raises(links.InvalidFile):
        links.read_answers(write(tmp_path / "a.csv", GOOD, columns=["wrong"] + links.COLUMNS[1:]))


def test_a_cut_off_file_is_refused(tmp_path):
    with pytest.raises(links.InvalidFile, match="cut off"):
        links.read_answers(write(tmp_path / "a.csv", GOOD, GOOD[:3]))


@pytest.mark.parametrize("options, expected", [([], ["rollback", "close"]), (["--commit"], ["commit", "close"])])
def test_only_commit_saves(tmp_path, monkeypatch, options, expected):
    calls = []

    class Connection:
        def __getattr__(self, name):
            return lambda: calls.append(name)

    monkeypatch.setattr("pipeline.load.db.connect", Connection)
    monkeypatch.setattr(links, "import_answers", lambda connection, rows: len(rows))
    links.main([str(write(tmp_path / "a.csv", GOOD)), *options])
    assert calls == expected


def test_remedies_are_matched_without_dots_and_held_ones_are_left_out(tmp_path, monkeypatch):
    def table(path, *rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        write(path, *rows[1:], columns=rows[0])

    monkeypatch.setattr(g, "PROCESSED", tmp_path)
    monkeypatch.setattr(g, "CURATED", tmp_path)
    monkeypatch.setattr(g, "read_csv", lambda path: list(csv.DictReader(path.open(encoding="utf-8-sig"))))
    table(tmp_path / "boericke_alias_exclusions.csv", ["source_code", "alias_norm"], ["BOERICKE_REP", "bad"])
    table(tmp_path / "boericke_alias_resolutions.csv", ["source_code", "alias", "alias_norm", "canonical_abbrev"],
          ["BOERICKE_REP", "Rhus t.", "rhus-t", "Rhus-t."], ["BOERICKE_REP", "Bad.", "bad", "Bad."])
    table(tmp_path / "kent" / "rubric_remedies.csv", ["rubric_key", "remedy_abbrev", "grade"], ["K", "Rhus-t.", "3"])
    table(tmp_path / "boericke_rep" / "rubric_remedies.csv", ["rubric_key", "remedy_abbrev", "grade"], ["B", "Rhus t", "2"], ["B", "Bad.", "1"])
    assert g.load_remedies({"K", "B"}) == {"K": {"Rhus-t.": 3}, "B": {"Rhus-t.": 2}}
