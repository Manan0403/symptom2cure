from __future__ import annotations

import json

from backend.app.repositories.postgres_repertory import PostgresRepertoryRepository
from backend.app.services.new_ranking import repertorize_single
from backend.app.services.rubric_search import search_rubrics


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []
        self.closed = False

    def execute(self, query, params):
        self.calls.append((query, params))

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, rows):
        self.fake_cursor = FakeCursor(rows)

    def cursor(self):
        return self.fake_cursor


def test_rank_single_uses_one_query_and_natural_grade_defaults():
    connection = FakeConnection([
        (10, "Acon.", "Aconitum Napellus", 2, 100.0, 5.0,
         "Pain (g.3), Burning (g.2)", {"11": 3, "12": 2}, "General source summary."),
    ])
    repository = PostgresRepertoryRepository(connection)

    result = repertorize_single(repository, [11, 12])

    assert len(connection.fake_cursor.calls) == 1
    query, params = connection.fake_cursor.calls[0]
    assert "GROUP BY remedy.remedy_id" in query
    assert params[0:3] == ([11, 12], 1, 2)
    assert json.loads(params[3]) == {"1": 1.0, "2": 2.0, "3": 3.0}
    assert connection.fake_cursor.closed
    assert result["remedies"][0]["coverage"] == "2/2"
    assert result["remedies"][0]["grid_vals"] == {11: 3, 12: 2}
    assert result["remedies"][0]["total_score"] == 5.0
    assert result["remedies"][0]["materia_summary"] == "General source summary."
    assert result["weights_used"] == {1: 1.0, 2: 2.0, 3: 3.0}


def test_rank_single_empty_selection_does_not_query_database():
    connection = FakeConnection([])
    assert PostgresRepertoryRepository(connection).rank_single([]) == []
    assert connection.fake_cursor.calls == []


def test_repertory_status_counts_all_aliases_and_mapped_remedies_separately():
    connection = FakeConnection([(
        "KENT", "Kent", 3, {"1": "Plain", "2": "Italic", "3": "Bold"},
        "Source credit", 41338, 652, 283990, 600,
    )])

    status = PostgresRepertoryRepository(connection).repertory_status("KENT")

    query, params = connection.fake_cursor.calls[0]
    assert "FROM public.remedy_alias AS alias" in query
    assert params == ("KENT",)
    assert status["total_remedies"] == 652
    assert status["linked_remedies"] == 600


def test_search_rubrics_filters_one_repertory_and_returns_ranked_rows():
    connection = FakeConnection([
        (321, "KENT", "HEAD", "headache", "HEAD > PAIN > headache", 2, 42, 1, 0.5455),
    ])
    repository = PostgresRepertoryRepository(connection)

    result = search_rubrics(repository, "hedache", "KENT", 25)

    assert len(connection.fake_cursor.calls) == 1
    query, params = connection.fake_cursor.calls[0]
    assert "OPERATOR(extensions.%%>>)" in query
    assert "strict_word_similarity" in query
    assert params[7] == "KENT"
    assert params[-1] == 25
    assert result == [{
        "rubric_id": 321,
        "repertory_code": "KENT",
        "chapter": "HEAD",
        "name": "headache",
        "path": "HEAD > PAIN > headache",
        "depth": 2,
        "sort_order": 42,
        "match_rank": 1,
        "score": 54.55,
    }]


def test_search_rubrics_empty_query_does_not_hit_database():
    connection = FakeConnection([])
    assert PostgresRepertoryRepository(connection).search_rubrics("  ") == []
    assert connection.fake_cursor.calls == []
