"""Offline P2.2 resolver tests. Candidate matches never change curated files."""

from __future__ import annotations

from pipeline.normalize import boericke_aliases as aliases


KENT = [
    {"canonical_abbrev": "Calc.", "full_name": "Calcarea Carbonica"},
    {"canonical_abbrev": "Nux-v.", "full_name": "Nux Vomica"},
    {"canonical_abbrev": "Rhus-t.", "full_name": "Rhus Toxicodendron"},
    {"canonical_abbrev": "Acon.", "full_name": "Aconitum Napellus"},
]


def test_boericke_mm_remedies_list_extracts_abbreviation_and_name(tmp_path):
    source = tmp_path / "remedies.htm"
    source.write_text(
        '<p><a>ACON</a> ------&gt; ACONITUM NAPELLUS<br>'
        '<a>CALC</a> ------&gt; CALCAREA CARBONICA (CHALK)<br></p>', encoding="utf-8")
    parsed = aliases.parse_boericke_mm_remedies(source)
    assert [(row.alias, row.full_name) for row in parsed] == [
        ("ACON", "ACONITUM NAPELLUS"), ("CALC", "CALCAREA CARBONICA (CHALK)")]


def test_known_plan_aliases_and_exact_names_resolve_without_guessing():
    sources = [
        aliases.SourceRemedy("BOERICKE_REP", "Calc. c.", 12),
        aliases.SourceRemedy("BOERICKE_REP", "Cal. c.", 2),
        aliases.SourceRemedy("BOERICKE_REP", "Rhus t.", 3),
        aliases.SourceRemedy("BOERICKE_REP", "Nux v.", 5),
        aliases.SourceRemedy("BOERICKE_MM", "ACON", 1, "ACONITUM NAPELLUS"),
    ]
    resolved, review, new = aliases.resolve_sources(sources, KENT, curated={})
    pairs = {(row["alias"], row["canonical_abbrev"]) for row in resolved}
    assert pairs == {("Calc. c.", "Calc."), ("Cal. c.", "Calc."),
                     ("Rhus t.", "Rhus-t."), ("Nux v.", "Nux-v."), ("ACON", "Acon.")}
    assert not review
    assert not new


def test_unmatched_and_fuzzy_suggestions_stay_in_review_file():
    source = [aliases.SourceRemedy("BOERICKE_MM", "ZZZZ", 1, "Unknown Remedy")]
    resolved, review, new = aliases.resolve_sources(source, KENT, curated={})
    assert not resolved
    assert len(review) == 1
    assert [review[0][f"suggestion_{rank}"] for rank in range(1, 4)]
    assert len(new) == 1 and new[0]["decision"] == "review_required"
    assert new[0]["candidate_canonical_abbrev"] == "Zzzz."


def test_curated_alias_overrides_automatic_candidate():
    source = [aliases.SourceRemedy("BOERICKE_REP", "Calc. c.", 1)]
    resolved, review, _ = aliases.resolve_sources(
        source, KENT, curated={("BOERICKE_REP", "calc-c"): "Calc."})
    assert resolved[0]["match_method"] == "curated"
    assert not review


def test_full_name_synonyms_are_compared_as_exact_variants():
    kent = [{"canonical_abbrev": "Calc.", "full_name": "Calcarea Carbonica"}]
    source = [aliases.SourceRemedy("BOERICKE_MM", "CALC-OTHER", 1,
                                   "CALCAREA CARBONICA (CHALK)")]
    resolved, review, _ = aliases.resolve_sources(source, kent, curated={})
    assert resolved[0]["canonical_abbrev"] == "Calc."
    assert resolved[0]["match_method"] == "exact_full_name"
    assert not review


def test_combined_doctor_sheet_keeps_decisions_blank():
    _, review, new = aliases.resolve_sources(
        [aliases.SourceRemedy("BOERICKE_REP", "Unknown", 7),
         aliases.SourceRemedy("BOERICKE_MM", "ZZZZ", 1, "Unknown Remedy")],
        KENT, curated={})
    rows = aliases.build_doctor_review(review, new)
    assert [row["review_type"] for row in rows] == ["alias_match", "alias_match", "new_remedy"]
    assert all(row["doctor_decision"] == "" and row["approved_canonical_abbrev"] == ""
               for row in rows)
