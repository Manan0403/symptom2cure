from fastapi.testclient import TestClient

from backend.app.api.v1.repertory_routes import get_repository
from backend.app.main import create_app


class FakeRepository:
    def repertory(self, code):
        if code.upper() != "KENT":
            return None
        return {"repertory_id": 1, "code": "KENT"}

    def repertory_status(self, code):
        return {"code": "KENT", "title": "Kent", "grade_max": 3,
                "grade_labels": {"1": "Plain", "2": "Italic", "3": "Bold"},
                "attribution": "Kent", "total_rubrics": 41338,
                "total_remedies": 652, "total_mappings": 283990,
                "linked_remedies": 600,
                "connected": True, "mode_label": "PostgreSQL repertory database"}

    def chapters(self, code):
        return [{"rubric_id": 1, "name": "HEAD", "parent_id": None,
                 "path": "HEAD", "has_children": True}]

    def rubric(self, code, rubric_id):
        if rubric_id != 1:
            return None
        return {"rubric_id": 1, "name": "HEAD", "parent_id": None,
                "path": "HEAD", "has_children": True}

    def children(self, code, parent_id):
        return [{"rubric_id": 2, "name": "PAIN", "parent_id": 1,
                 "path": "HEAD > PAIN", "has_children": True}]

    def search_rubrics(self, query, code, limit):
        return [{"rubric_id": 3, "name": "headache", "path": "HEAD > PAIN > headache"}]

    def remedy(self, remedy_id):
        return {"remedy_id": remedy_id, "abbreviation": "Acon.",
                "full_name": "Aconitum Napellus", "has_materia_medica": False,
                "materia_summary": None}

    def rank_single(self, rubric_ids, weights, repertory_id):
        return [{"remedy_id": 5, "abbreviation": "Acon.",
                 "full_name": "Aconitum Napellus", "coverage": "1/1",
                 "coverage_count": 1, "coverage_pct": 100.0,
                 "total_score": 3.0, "details": "headache (g.3)",
                 "grid_vals": {3: 3}}]


def client():
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: FakeRepository()
    return TestClient(app)


def test_status_and_chapters_use_scoped_postgres_api():
    test_client = client()
    status = test_client.get("/api/v1/repertories/KENT/status")
    chapters = test_client.get("/api/v1/repertories/KENT/chapters")

    assert status.status_code == 200
    assert status.json()["total_rubrics"] == 41338
    assert status.json()["total_remedies"] == 652
    assert status.json()["linked_remedies"] == 600
    assert chapters.json()[0]["name"] == "HEAD"


def test_search_and_tree_routes_return_database_rubrics():
    test_client = client()
    search = test_client.get("/api/v1/repertories/KENT/rubrics/search?q=hedache")
    children = test_client.get("/api/v1/repertories/KENT/rubrics/1/children")

    assert search.json()[0]["path"] == "HEAD > PAIN > headache"
    assert children.json()[0]["name"] == "PAIN"


def test_analysis_and_remedy_routes_use_natural_grades_and_real_metadata():
    test_client = client()
    analysis = test_client.post(
        "/api/v1/repertories/KENT/repertorize",
        json={"rubric_ids": [3], "weights": {"1": 1, "2": 2, "3": 3}},
    )
    remedy = test_client.get("/api/v1/repertories/KENT/remedies/5")

    assert analysis.json()["remedies"][0]["total_score"] == 3.0
    assert analysis.json()["weights_used"] == {"1": 1.0, "2": 2.0, "3": 3.0}
    assert remedy.json()["has_materia_medica"] is False
    assert remedy.json()["materia_summary"] is None
