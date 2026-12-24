"""Combined analysis rules (plan §4). No database: a small in-memory book stands in for it."""
import random

import pytest
from fastapi.testclient import TestClient

from backend.app.api.v1.analysis_routes import get_analysis_repository
from backend.app.main import create_app

GRADE_MAX = {"KENT": 3, "BOERICKE_REP": 2}


class FakeBooks:
    def __init__(self, rubrics, links=()):
        self.rubrics = rubrics  # {rubric_id: (book, {abbrev: grade})}
        self.links = links      # verified equivalents, as pairs

    def grade_maximums(self, codes):
        return {code: GRADE_MAX[code] for code in codes if code in GRADE_MAX}

    def expand_rubrics(self, rubric_ids, codes, follow_links):
        rows = []
        for basket_id in rubric_ids:
            ids = {basket_id}
            if follow_links:
                ids |= {b if a == basket_id else a for a, b in self.links if basket_id in (a, b)}
            rows += [{"basket_id": basket_id, "rubric_id": i, "repertory": self.rubrics[i][0], "path": f"PATH > {i}"}
                     for i in sorted(ids) if i in self.rubrics and self.rubrics[i][0] in codes]
        return rows

    def evidence(self, rubric_ids):
        names = sorted({name for i in rubric_ids for name in self.rubrics[i][1]}, key=str.lower)
        return [{"remedy_id": n, "abbrev": name, "full_name": name, "has_mm": [],
                 "grades": {i: self.rubrics[i][1][name] for i in rubric_ids if name in self.rubrics[i][1]}}
                for n, name in enumerate(names, 1)]


def post(books, rubrics, **options):
    app = create_app()
    app.dependency_overrides[get_analysis_repository] = lambda: books
    rows = [row if isinstance(row, dict) else {"rubric_id": row} for row in rubrics]
    return TestClient(app).post("/api/v1/analysis", json={"rubrics": rows, **options})


def scores(response):
    assert response.status_code == 200, response.text
    return [(row["remedy"]["abbrev"], row["coverage"], round(row["score"], 2)) for row in response.json()["remedies"]]


PLAN_EXAMPLE = {
    1: ("KENT", {"Bell.": 3, "Cham.": 3, "Puls.": 2, "Merc.": 1}),
    2: ("BOERICKE_REP", {"Cham.": 2, "Puls.": 2, "Bell.": 1}),
}


@pytest.mark.parametrize("chosen", [1, 2])
def test_plan_example_is_reproduced_from_either_book(chosen):
    response = post(FakeBooks(PLAN_EXAMPLE, [(1, 2)]), [chosen])
    assert scores(response) == [("Bell.", 1, 1.25), ("Cham.", 1, 1.25), ("Puls.", 1, 1.25), ("Merc.", 1, 0.33)]
    puls = response.json()["remedies"][2]["per_rubric"][0]
    assert puls["evidence"] == {"KENT": {"rubric_id": 1, "grade": 2, "grade_max": 3},
                                "BOERICKE_REP": {"rubric_id": 2, "grade": 2, "grade_max": 2}}
    assert (puls["base"], puls["agree"], puls["s"]) == (1.0, 2, 1.25)
    assert [row["agreement_avg"] for row in response.json()["remedies"]] == [2, 2, 2, 1]


def test_kent_only_order_equals_classic_ranking():
    rng = random.Random(46)
    for _ in range(200):
        names = [f"R{i}." for i in range(40)]
        rubrics = {i: ("KENT", {name: rng.randint(1, 3) for name in rng.sample(names, rng.randint(1, 30))})
                   for i in range(1, rng.randint(2, 12))}
        classic = {}
        for _, grades in rubrics.values():
            for name, grade in grades.items():
                covered, total = classic.get(name, (0, 0))
                classic[name] = (covered + 1, total + grade)
        expected = sorted(classic, key=lambda name: (-classic[name][0], -classic[name][1], name.lower()))
        for options in ({"repertories": ["KENT"]}, {}, {"mode": "single", "repertories": ["KENT"]}):
            assert [row[0] for row in scores(post(FakeBooks(rubrics), list(rubrics), **options))] == expected


def test_single_mode_ignores_links_and_uses_grade_weights():
    books = FakeBooks(PLAN_EXAMPLE, [(1, 2)])
    assert scores(post(books, [1], mode="single", repertories=["KENT"])) == [
        ("Bell.", 1, 3), ("Cham.", 1, 3), ("Puls.", 1, 2), ("Merc.", 1, 1)]
    weighted = post(books, [1], mode="single", repertories=["KENT"], grade_weights={"1": 9})
    assert scores(weighted)[0] == ("Merc.", 1, 9)
    same_book = FakeBooks({1: ("KENT", {"A.": 1}), 2: ("KENT", {"B.": 3})}, [(1, 2)])
    assert scores(post(same_book, [1], mode="single", repertories=["KENT"])) == [("A.", 1, 1)]


def test_disabled_book_adds_nothing():
    response = post(FakeBooks(PLAN_EXAMPLE, [(1, 2)]), [1], repertories=["kent"])
    assert scores(response)[0] == ("Bell.", 1, 1.0)
    assert response.json()["rubrics"][0]["equivalents"] == []


def test_eliminative_rubric_drops_remedies_that_miss_it():
    books = FakeBooks({1: ("KENT", {"A.": 3, "B.": 3}), 2: ("KENT", {"B.": 1, "C.": 3}), 3: ("BOERICKE_REP", {"A.": 1})})
    assert [row[0] for row in scores(post(books, [1, 2]))] == ["B.", "A.", "C."]
    assert [row[0] for row in scores(post(books, [1, {"rubric_id": 2, "eliminative": True}]))] == ["B.", "C."]
    linked = FakeBooks(books.rubrics, [(2, 3)])  # Boericke's equivalent also counts as covering it.
    assert [row[0] for row in scores(post(linked, [1, {"rubric_id": 2, "eliminative": True}]))] == ["A.", "B.", "C."]


def test_importance_weights_and_sort_change_the_score():
    books = FakeBooks({1: ("KENT", {"A.": 3}), 2: ("KENT", {"B.": 1}), 3: ("KENT", {"B.": 1})})
    important = [{"rubric_id": 1, "importance": 4}, 2, 3]
    assert scores(post(books, important)) == [("B.", 2, 0.67), ("A.", 1, 4.0)]
    assert scores(post(books, important, sort="score")) == [("A.", 1, 4.0), ("B.", 2, 0.67)]
    tuned = post(FakeBooks(PLAN_EXAMPLE, [(1, 2)]), [1], repertory_weights={"BOERICKE_REP": 0.5}, agreement_bonus=0)
    assert scores(tuned)[2] == ("Puls.", 1, 0.67)


def test_strongest_of_several_equivalents_counts_once_per_book():
    books = FakeBooks({1: ("KENT", {"A.": 1}), 2: ("BOERICKE_REP", {"A.": 1}), 3: ("BOERICKE_REP", {"A.": 2})}, [(1, 2), (1, 3)])
    row = post(books, [1]).json()["remedies"][0]["per_rubric"][0]
    assert row["agree"] == 2 and row["evidence"]["BOERICKE_REP"]["rubric_id"] == 3


def test_the_same_symptom_chosen_in_both_books_is_reported():
    assert post(FakeBooks(PLAN_EXAMPLE, [(1, 2)]), [2, 1]).json()["overlaps"] == [[1, 2]]
    assert post(FakeBooks(PLAN_EXAMPLE), [2, 1]).json()["overlaps"] == []


@pytest.mark.parametrize("rubrics, options, status", [
    ([99], {}, 422),
    ([2], {"repertories": ["KENT"]}, 422),
    ([1], {"repertories": ["NOBOOK"]}, 404),
    ([], {}, 422),
    ([1, 1], {}, 422),
    ([{"rubric_id": 1, "importance": 5}], {}, 422),
    ([1], {"mode": "single"}, 422),
    ([1], {"grade_weights": {"1": 2}}, 422),
    ([1], {"repertory_weights": {"OTHER": 1}}, 422),
    ([1], {"agreement_bonus": -1}, 422),
    ([1], {"repertories": ["KENT\u0000"]}, 422),
])
def test_bad_requests_are_refused(rubrics, options, status):
    # A Kent-only search must not count a Boericke rubric through its Kent equivalent either.
    assert post(FakeBooks(PLAN_EXAMPLE, [(1, 2)]), rubrics, **options).status_code == status


@pytest.mark.parametrize("value", ["NaN", "Infinity", "1e999"])
def test_numbers_that_are_not_finite_are_refused(value):
    app = create_app()
    app.dependency_overrides[get_analysis_repository] = lambda: FakeBooks(PLAN_EXAMPLE)
    response = TestClient(app, raise_server_exceptions=False).post(
        "/api/v1/analysis", content='{"rubrics": [{"rubric_id": 1}], "agreement_bonus": %s}' % value,
        headers={"Content-Type": "application/json"})
    assert response.status_code == 422 and response.json()["detail"][0]["loc"][-1] == "agreement_bonus"
