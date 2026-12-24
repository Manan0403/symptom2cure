import csv

from pipeline.load import boericke_mm_to_db as loader


def _write_csv(path, headers, rows):
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _inputs(tmp_path, linked_count):
    paths = {name: tmp_path / f"{name}.csv" for name in
             ("monographs", "sections", "resolutions", "aliases", "section_map", "kent", "conflicts")}
    mons, sections, resolutions = [], [], []
    for index in range(50):
        key, abbrev = f"BOOK|R{index}", f"R{index}."
        mons.append({"monograph_key": key, "book_code": "BOERICKE_MM", "remedy_abbrev": f"R{index}",
                     "source_abbrev": abbrev, "title": f"REMEDY {index}", "common_name": "",
                     "source_path": f"r/{index}.htm", "sort_order": str(index + 1)})
        sections.append({"monograph_key": key, "section_key": "general", "section_title": "General",
                         "ordinal": "1", "body_html": "<p>Text.</p>", "body_text": "Text.",
                         "search_text": "text."})
        if index < linked_count:
            resolutions.append({"source_code": "BOERICKE_MM", "alias": abbrev,
                                "alias_norm": f"r{index}", "canonical_abbrev": "Known.",
                                "occurrences": "1", "full_name": "", "match_method": "curated"})
    _write_csv(paths["monographs"], list(mons[0]), mons)
    _write_csv(paths["sections"], list(sections[0]), sections)
    _write_csv(paths["resolutions"], ["source_code", "alias", "alias_norm", "canonical_abbrev",
                                      "occurrences", "full_name", "match_method"], resolutions)
    _write_csv(paths["aliases"], ["source_code", "alias", "canonical_abbrev", "full_name", "decided_by", "note"], [])
    _write_csv(paths["section_map"], ["book_code", "printed_heading", "section_key"], [])
    _write_csv(paths["kent"], ["canonical_abbrev", "full_name"],
               [{"canonical_abbrev": "Known.", "full_name": "Known Remedy"}])
    _write_csv(paths["conflicts"], ["source_code", "normalized_alias", "conflict_type"], [])
    return paths


def _point_loader_at(monkeypatch, paths):
    for name, constant in (("monographs", "MONOGRAPHS"), ("sections", "SECTIONS"),
                           ("resolutions", "RESOLUTIONS"), ("aliases", "CURATED_ALIASES"),
                           ("section_map", "SECTION_MAP"), ("kent", "KENT_REMEDIES")):
        monkeypatch.setattr(loader, constant, paths[name])
    monkeypatch.setattr(loader, "DOCTOR_CONFLICTS", paths["conflicts"])


def test_prepare_accepts_exactly_98_percent_coverage(tmp_path, monkeypatch):
    _point_loader_at(monkeypatch, _inputs(tmp_path, linked_count=49))
    prepared = loader.prepare()
    assert not prepared["errors"]
    assert len(prepared["monographs"]) == 50
    assert len(prepared["linked"]) == 49
    assert len(prepared["unlinked"]) == 1


def test_prepare_rejects_coverage_below_98_percent(tmp_path, monkeypatch):
    _point_loader_at(monkeypatch, _inputs(tmp_path, linked_count=48))
    prepared = loader.prepare()
    assert any("need 98%" in error for error in prepared["errors"])


def test_prepare_holds_doctor_conflicts_unlinked(tmp_path, monkeypatch):
    paths = _inputs(tmp_path, linked_count=49)
    _write_csv(paths["conflicts"], ["source_code", "normalized_alias", "conflict_type"],
               [{"source_code": "BOERICKE_MM", "normalized_alias": "r0",
                 "conflict_type": "source_full_name_conflicts_with_target_remedy"}])
    _point_loader_at(monkeypatch, paths)
    prepared = loader.prepare()
    assert len(prepared["linked"]) == 48
    held = next(r for r in prepared["unlinked"] if r["source_abbrev"] == "R0.")
    assert prepared["unlinked_reasons"][held["monograph_key"]] == "Held for BHMS identity/conflict review"
    assert any("need 98%" in error for error in prepared["errors"])

