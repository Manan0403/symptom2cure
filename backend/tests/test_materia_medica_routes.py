from fastapi.testclient import TestClient

from backend.app.api.v1.materia_medica_routes import get_mm_repository
from backend.app.main import create_app


class FakeMMRepository:
    def books(self):
        return [{"book_id": 1, "code": "BOERICKE_MM", "title": "Pocket Manual",
                 "author": "William Boericke", "year": 1927, "edition": "9th",
                 "source_url": "http://example.test", "attribution": "Public domain text",
                 "has_sections": True, "monograph_count": 688}]

    def has_book(self, code):
        return code.upper() == "BOERICKE_MM"

    def book_index(self, code, letter=None):
        return [{"monograph_id": 1, "remedy_id": 7, "abbreviation": "Acon.",
                 "title": "ACONITUM NAPELLUS", "common_name": "Monkshood", "sort_order": 1}]

    def monographs_for_remedy(self, remedy_id, books=None):
        return [{"monograph_id": 1, "book_code": "BOERICKE_MM", "book_title": "Pocket Manual",
                 "attribution": "Public domain text",
                 "remedy_id": remedy_id, "abbreviation": "Acon.", "title": "ACONITUM NAPELLUS",
                 "common_name": "Monkshood", "source_url": "http://example.test/acon.htm",
                 "sections": [{"section_key": "stomach", "section_title": "Stomach", "ordinal": 5,
                               "body_html": "<p>Burning.</p>", "body_text": "Burning."}]}]

    def monograph_by_title(self, code, title):
        return {"monograph_id": 88, "book_code": code, "book_title": "Pocket Manual",
                "attribution": "Public domain text",
                "remedy_id": None, "abbreviation": None, "title": title, "common_name": None,
                "source_url": "http://example.test/source.htm", "sections": []}

    def search_mm(self, query, books, sections, limit, offset):
        return [{"monograph_id": 1, "remedy_id": 7, "abbreviation": "Acon.",
                 "remedy_name": "Aconitum Napellus", "monograph_title": "ACONITUM NAPELLUS",
                 "book_code": "BOERICKE_MM", "book_title": "Pocket Manual", "section_key": "stomach",
                 "section_title": "Stomach", "headline": "<b>Burning</b> stomach", "rank": 0.4}]

    def compare(self, remedy_ids, books, book, sections):
        return [{"remedy_id": remedy_ids[0], "abbreviation": "Acon.", "full_name": "Aconitum Napellus",
                 "book_code": "BOERICKE_MM", "monograph_title": "ACONITUM NAPELLUS",
                 "section_key": "mind", "section_title": "Mind", "body_html": "<p>Fear.</p>",
                 "body_text": "Fear.", "ordinal": 1}]

    def search_remedies(self, query, limit):
        return [{"remedy_id": 7, "abbreviation": "Acon.", "full_name": "Aconitum Napellus",
                 "common_name": "Monkshood", "kingdom": "plant", "aliases": [], "materia_medica": []}]

    def remedy_card(self, remedy_id):
        if remedy_id != 7:
            return None
        return {"remedy_id": 7, "abbreviation": "Acon.", "full_name": "Aconitum Napellus",
                "common_name": "Monkshood", "kingdom": "plant", "aliases": [], "materia_medica": []}

    def remedy_rubrics(self, remedy_id, repertory, min_grade, limit):
        return [{"rubric_id": 9, "repertory_code": "KENT", "chapter": "STOMACH",
                 "name": "Burning", "path": "STOMACH > PAIN > Burning", "grade": 3}]


def client():
    app = create_app()
    app.dependency_overrides[get_mm_repository] = lambda: FakeMMRepository()
    return TestClient(app)


def test_materia_medica_and_remedy_endpoints_return_typed_data():
    test_client = client()
    assert test_client.get("/api/v1/mm/books").json()[0]["monograph_count"] == 688
    assert test_client.get("/api/v1/mm/books/boericke_mm/index?letter=a").json()[0]["abbreviation"] == "Acon."
    assert test_client.get("/api/v1/mm/remedies/7?books=BOERICKE_MM").json()[0]["sections"][0]["section_key"] == "stomach"
    assert test_client.get("/api/v1/mm/books/BOERICKE_MM/monographs/UNLINKED").json()["remedy_id"] is None
    assert test_client.get("/api/v1/mm/search?q=burning+stomach&sections=stomach&page=2").json()[0]["rank"] == 0.4
    assert test_client.get("/api/v1/mm/compare?remedies=7,8&book=BOERICKE_MM").json()[0]["remedy_id"] == 7
    assert test_client.get("/api/v1/mm/compare?remedy=7&books=BOERICKE_MM,KENT_LECT").status_code == 200
    assert test_client.get("/api/v1/remedies?q=acon").json()[0]["abbreviation"] == "Acon."
    assert test_client.get("/api/v1/remedies/7").json()["materia_medica"] == []
    assert test_client.get("/api/v1/remedies/7/rubrics?repertory=KENT&min_grade=2").json()[0]["grade"] == 3


def test_materia_medica_routes_reject_invalid_filters_and_unknown_rows():
    test_client = client()
    assert test_client.get("/api/v1/mm/books/unknown/index").status_code == 404
    assert test_client.get("/api/v1/mm/books/BOERICKE_MM/index?letter=ab").status_code == 422
    assert test_client.get("/api/v1/mm/search?q=%20%20").status_code == 422
    assert test_client.get("/api/v1/mm/compare").status_code == 422
    assert test_client.get("/api/v1/mm/compare?remedies=abc").status_code == 422
    assert test_client.get("/api/v1/remedies/99").status_code == 404
    assert test_client.get("/api/v1/remedies?q=x&limit=101").status_code == 422
