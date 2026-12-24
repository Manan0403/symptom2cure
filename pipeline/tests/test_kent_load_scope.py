"""Tests for the scope filter of pipeline/load/kent_to_db.py (no database needed)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipeline.load import kent_to_db  # noqa: E402
from pipeline.load.kent_to_db import ScopeError, select_in_scope  # noqa: E402


def rub(key, chapter, depth, main):
    return {"rubric_key": key, "chapter": chapter, "depth": str(depth), "main_key": main}


RUBRICS = [
    rub("KENT|MIND", "MIND", 0, "MIND"),
    rub("KENT|MIND>FEAR", "MIND", 1, "FEAR"),
    rub("KENT|MIND>FEAR>night", "MIND", 2, "FEAR"),
    rub("KENT|MIND>JOY", "MIND", 1, "JOY"),
    rub("KENT|HEAD", "HEAD", 0, "HEAD"),
    rub("KENT|HEAD>PAIN", "HEAD", 1, "PAIN"),
    rub("KENT|EYE", "EYE", 0, "EYE"),
]


def keys(rows):
    return [r["rubric_key"] for r in rows]


def test_all_and_listed_main_rubrics_keep_chapter_root():
    scope = {"chapters": {"MIND": {"include": ["FEAR"]}, "HEAD": {"include": "all"}}}
    assert keys(select_in_scope(RUBRICS, scope)) == [
        "KENT|MIND", "KENT|MIND>FEAR", "KENT|MIND>FEAR>night", "KENT|HEAD", "KENT|HEAD>PAIN"]


def test_unknown_names_fail_loudly():
    scope = {"chapters": {"MIND": {"include": ["FAER"]}, "EARS": {"include": "all"}}}
    with pytest.raises(ScopeError) as e:
        select_in_scope(RUBRICS, scope)
    assert "'FAER' not found" in str(e.value) and "'EARS' not found" in str(e.value)


def test_link_counts_are_derived_per_stable_rubric_key():
    links = [
        {"rubric_key": "KENT|MIND>FEAR", "remedy_abbrev": "Acon.", "grade": "3"},
        {"rubric_key": "KENT|MIND>FEAR", "remedy_abbrev": "Bell.", "grade": "2"},
        {"rubric_key": "KENT|MIND>JOY", "remedy_abbrev": "Puls.", "grade": "1"},
    ]
    assert kent_to_db.count_links_by_rubric(links) == {
        "KENT|MIND>FEAR": 2,
        "KENT|MIND>JOY": 1,
    }


def test_csv_preflight_reports_scope_counts_and_unresolved_tokens(tmp_path, monkeypatch):
    processed = tmp_path / "kent"
    processed.mkdir()
    (processed / "rubrics.csv").write_text(
        "rubric_key,parent_key,chapter,main_key,name,path,depth,sort_order,see_also,source_page\n"
        "KENT|MIND,,MIND,MIND,MIND,MIND,0,1,,,\n"
        "KENT|MIND>FEAR,KENT|MIND,MIND,FEAR,FEAR,MIND > FEAR,1,2,,,\n"
        "KENT|MIND>FEAR>night,KENT|MIND>FEAR,MIND,FEAR,night,MIND > FEAR > night,2,3,,,\n",
        encoding="utf-8")
    (processed / "rubric_remedies.csv").write_text(
        "rubric_key,remedy_abbrev,grade\nKENT|MIND>FEAR,Acon.,3\nKENT|MIND>FEAR>night,Nux-v.,2\n",
        encoding="utf-8")
    (processed / "remedies.csv").write_text(
        "canonical_abbrev,full_name,alias_norm\nAcon.,Aconitum,acon\nNux-v.,Nux Vomica,nux-v\n",
        encoding="utf-8")
    (processed / "unresolved_remedies.csv").write_text(
        "source_code,alias,occurrences,chapter,main_key,rubric_key\n"
        "KENT,bism.,2,MIND,FEAR,KENT|MIND>FEAR\n",
        encoding="utf-8")
    scope_file = tmp_path / "scope.yaml"
    scope_file.write_text("repertory: KENT\nchapters:\n  MIND:\n    include: [FEAR]\n", encoding="utf-8")
    monkeypatch.setattr(kent_to_db, "PROCESSED", processed)
    monkeypatch.setattr(kent_to_db, "SCOPE_FILE", scope_file)

    report = kent_to_db.validate_inputs()
    assert report["rubrics"] == 3
    assert report["links"] == 2
    assert report["grades"] == {3: 1, 2: 1}
    assert report["chapters"]["MIND"]["remedies"] == 2
    assert len(report["zero_remedy"]) == 1
    assert report["unresolved_in_scope"][0]["alias"] == "bism."
    assert report["unresolved_occurrences"] == 2
    assert "unresolved remedy tokens: 2" in report["errors"]


def test_csv_preflight_detects_duplicate_stable_keys(tmp_path, monkeypatch):
    processed = tmp_path / "kent"
    processed.mkdir()
    (processed / "rubrics.csv").write_text(
        "rubric_key,parent_key,chapter,main_key,name,path,depth,sort_order,see_also,source_page\n"
        "KENT|HEAD,,HEAD,HEAD,HEAD,HEAD,0,1,,,\n"
        "KENT|HEAD,,HEAD,HEAD,HEAD,HEAD,0,2,,,\n", encoding="utf-8")
    (processed / "rubric_remedies.csv").write_text("rubric_key,remedy_abbrev,grade\n", encoding="utf-8")
    (processed / "remedies.csv").write_text("canonical_abbrev,full_name,alias_norm\n", encoding="utf-8")
    (processed / "unresolved_remedies.csv").write_text(
        "source_code,alias,occurrences,chapter,main_key,rubric_key\n", encoding="utf-8")
    scope_file = tmp_path / "scope.yaml"
    scope_file.write_text("repertory: KENT\nchapters:\n  HEAD:\n    include: all\n", encoding="utf-8")
    monkeypatch.setattr(kent_to_db, "PROCESSED", processed)
    monkeypatch.setattr(kent_to_db, "SCOPE_FILE", scope_file)

    report = kent_to_db.validate_inputs()
    assert report["duplicate_keys"] == ["KENT|HEAD"]
    assert "duplicate rubric keys: 1" in report["errors"]
