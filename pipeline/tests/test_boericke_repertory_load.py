import csv

from pipeline.load import boericke_repertory_to_db as loader


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def test_scope_validation_and_alias_hold_prevent_bad_load(tmp_path, monkeypatch):
    processed = tmp_path / "processed"
    curated = tmp_path / "curated"
    report_dir = tmp_path / "reports"
    monkeypatch.setattr(loader, "PROCESSED", processed / "boericke_rep")
    monkeypatch.setattr(loader, "SCOPE", curated / "boericke_scope.yaml")
    monkeypatch.setattr(loader, "RESOLUTIONS", processed / "boericke_alias_resolutions.csv")
    monkeypatch.setattr(loader, "DATA", tmp_path)

    (curated / "boericke_scope.yaml").parent.mkdir(parents=True, exist_ok=True)
    (curated / "boericke_scope.yaml").write_text(
        "repertory: BOERICKE_REP\nsections:\n  stomach: {include: all}\n", encoding="utf-8")
    fields = ["rubric_key", "parent_key", "chapter", "main_key", "name", "path", "depth",
              "sort_order", "see_also", "source_page", "source_anchor"]
    write_csv(loader.PROCESSED / "rubrics.csv", fields, [
        dict(zip(fields, ["BOERICKE_REP|stomach", "", "stomach", "", "stomach", "STOMACH", "0", "1", "", "stomach.htm", ""])),
        dict(zip(fields, ["BOERICKE_REP|stomach>PAIN", "BOERICKE_REP|stomach", "stomach", "PAIN", "PAIN", "STOMACH > PAIN", "1", "2", "", "stomach.htm", "pain"])),
    ])
    link_fields = ["rubric_key", "remedy_abbrev", "grade"]
    write_csv(loader.PROCESSED / "rubric_remedies.csv", link_fields, [
        dict(zip(link_fields, ["BOERICKE_REP|stomach>PAIN", "Acon.", "2"])),
        dict(zip(link_fields, ["BOERICKE_REP|stomach>PAIN", "New.", "1"])),
        dict(zip(link_fields, ["BOERICKE_REP|stomach>PAIN", "Unknown.", "1"])),
    ])
    write_csv(loader.RESOLUTIONS, ["source_code", "alias", "alias_norm", "canonical_abbrev"], [
        {"source_code": "BOERICKE_REP", "alias": "Acon.", "alias_norm": "acon", "canonical_abbrev": "Acon."},
        {"source_code": "BOERICKE_REP", "alias": "New.", "alias_norm": "new", "canonical_abbrev": "New."},
    ])
    write_csv(tmp_path / "processed/kent/remedies.csv", ["canonical_abbrev", "full_name"], [
        {"canonical_abbrev": "Acon.", "full_name": "Aconitum Napellus"},
    ])
    write_csv(curated / "remedy_aliases.csv", ["source_code", "alias", "canonical_abbrev", "full_name", "note"], [])

    result = loader.validate_inputs()
    assert len(result["rubrics"]) == 2
    assert len(result["load_links"]) == 2
    assert any("canonical remedy targets missing" in error for error in result["errors"])
    assert result["unresolved"] == {"Unknown.": 1}
    assert any("unresolved in-scope remedy aliases" in error for error in result["errors"])

    # Holding undecided remedies leaves out only their links, says so, and still blocks on other faults.
    held = loader.validate_inputs(hold_undecided=True)
    assert [row["remedy_abbrev"] for row in held["load_links"]] == ["Acon."]
    assert [row["remedy_abbrev"] for row in held["held_links"]] == ["New."] and held["unknown_targets"] == ["New."]
    assert len(held["errors"]) == 1 and "unresolved in-scope remedy aliases" in held["errors"][0]
    assert "held back until the remedy is decided: **1**" in loader.render(held)


def test_continuation_pages_belong_to_their_section():
    """The book splits long sections over respiratory.htm, respiratory2.htm, respiratory3.htm."""
    def rubric(chapter, name, page, depth="1"):
        return {"chapter": chapter, "main_key": name, "name": name, "depth": depth, "source_page": page}

    rubrics = [rubric("respiratory", "", "respiratory.htm", "0"), rubric("respiratory", "LARYNX", "respiratory.htm"),
               rubric("respiratory", "COUGH", "respiratory2.htm"), rubric("respiratory", "TRACHEA", "respiratory3.htm"),
               rubric("eyes", "LIDS", "eyes2.htm")]
    everything = loader.select_scope(rubrics, {"sections": {"respiratory": {"include": "all"}}})
    assert [row["name"] for row in everything] == ["", "LARYNX", "COUGH", "TRACHEA"]
    named = loader.select_scope(rubrics, {"sections": {"respiratory": {"include": ["COUGH"]}}})
    assert [row["name"] for row in named] == ["", "COUGH"]
