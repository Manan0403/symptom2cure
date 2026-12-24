"""The combined analysis queries on a real PostgreSQL. Runs only where TEST_DATABASE_URL names a local, empty one."""
import os
import random
from pathlib import Path

import psycopg2
import pytest
from psycopg2.extensions import parse_dsn

from backend.app.repositories.postgres_analysis import PostgresAnalysisRepository
from backend.app.repositories.postgres_repertory import PostgresRepertoryRepository
from backend.app.schemas.analysis import AnalysisRequest
from backend.app.services.combined_analysis import analyse
from backend.app.services.new_ranking import repertorize_single

URL = os.environ.get("TEST_DATABASE_URL", "")
# GitHub sets REQUIRE_TEST_DATABASE, so a missing address fails there instead of skipping quietly.
pytestmark = pytest.mark.skipif(not URL and not os.environ.get("REQUIRE_TEST_DATABASE"), reason="needs TEST_DATABASE_URL")
MIGRATIONS = Path(__file__).resolve().parents[2] / "db" / "migrations"
KENT = list(range(1, 13))


@pytest.fixture(scope="module")
def connection():
    host = parse_dsn(URL).get("host", "")
    assert host in ("localhost", "127.0.0.1") or host.startswith("/"), "Refusing: not a local test database."
    connection = psycopg2.connect(URL)
    with connection.cursor() as cursor:
        cursor.execute("SELECT to_regclass('public.repertory')")
        assert cursor.fetchone()[0] is None, "Refusing: this database is not empty."
        for file in sorted(MIGRATIONS.glob("*.sql")):
            cursor.execute(file.read_text(encoding="utf-8"))
        cursor.execute("""INSERT INTO public.repertory (repertory_id, code, title, author, grade_max, grade_labels, attribution)
                          VALUES (1, 'KENT', 'k', 'k', 3, '{}', 'k'), (2, 'BOERICKE_REP', 'b', 'b', 2, '{}', 'b')""")
        # Mixed case and punctuation, so that a different sort order in Python would show up in ties.
        names = [f"{'Ab' if n % 2 else 'aB'}{'-' if n % 3 else ''}{n % 7}{'c' * (n % 4)}{n}." for n in range(1, 61)]
        for remedy_id, name in enumerate(names, 1):
            cursor.execute("INSERT INTO public.remedy (remedy_id, canonical_abbrev, full_name) VALUES (%s, %s, %s)", (remedy_id, name, name))
        rng = random.Random(46)
        for rubric_id in KENT + [101, 102, 103, 104]:
            book = 1 if rubric_id < 100 else 2
            cursor.execute("""INSERT INTO public.rubric (rubric_id, repertory_id, rubric_key, chapter, name, main_key, path, depth, sort_order)
                              VALUES (%s, %s, %s, 'C', 'n', 'N', %s, 1, %s)""", (rubric_id, book, f"key-{rubric_id}", f"C > {rubric_id}", rubric_id))
            for remedy_id in rng.sample(range(1, 61), 35):
                cursor.execute("INSERT INTO public.rubric_remedy VALUES (%s, %s, %s)", (rubric_id, remedy_id, rng.randint(1, 3 if book == 1 else 2)))
        cursor.execute("""INSERT INTO public.rubric_link (rubric_a, rubric_b, relation, status, method) VALUES
                          (1, 101, 'equivalent', 'verified', 'manual'), (1, 102, 'equivalent', 'candidate', 'auto-v1'),
                          (1, 103, 'equivalent', 'rejected', 'manual'), (1, 104, 'related', 'verified', 'manual')""")
        # The plan's worked example (§4.4), and one remedy with two Materia Medica books.
        for rubric_id, book, grades in ((201, 1, (3, 3, 2, 1)), (202, 2, (1, 2, 2, None))):
            cursor.execute("""INSERT INTO public.rubric (rubric_id, repertory_id, rubric_key, chapter, name, main_key, path, depth, sort_order)
                              VALUES (%s, %s, %s, 'C', 'n', 'N', %s, 1, %s)""", (rubric_id, book, f"key-{rubric_id}", f"C > {rubric_id}", rubric_id))
            for remedy_id, grade in zip((901, 902, 903, 904), grades):
                cursor.execute("INSERT INTO public.remedy (remedy_id, canonical_abbrev, full_name) VALUES (%s, %s, 'n') ON CONFLICT DO NOTHING",
                               (remedy_id, {901: "Bell.", 902: "Cham.", 903: "Puls.", 904: "Merc."}[remedy_id]))
                if grade:
                    cursor.execute("INSERT INTO public.rubric_remedy VALUES (%s, %s, %s)", (rubric_id, remedy_id, grade))
        cursor.execute("INSERT INTO public.rubric_link (rubric_a, rubric_b, relation, status, method) VALUES (201, 202, 'equivalent', 'verified', 'manual')")
        cursor.execute("""INSERT INTO public.mm_book (book_id, code, title, author, attribution)
                          VALUES (1, 'KENT_LECT', 't', 'a', 'x'), (2, 'BOERICKE_MM', 't', 'a', 'x')""")
        cursor.execute("INSERT INTO public.mm_monograph (book_id, remedy_id, title, sort_order) VALUES (1, 902, 't1', 1), (2, 902, 't2', 1)")
    yield connection
    connection.rollback()
    connection.close()


def run(connection, ids, **options):
    return analyse(PostgresAnalysisRepository(connection), AnalysisRequest(rubrics=[{"rubric_id": i} for i in ids], **options))


@pytest.mark.parametrize("size", [1, 2, 5, 12])
def test_kent_only_order_equals_classic_ranking(connection, size):
    classic = repertorize_single(PostgresRepertoryRepository(connection), KENT[:size], None, 1)["remedies"]
    expected = [(row["remedy_id"], row["coverage_count"]) for row in classic]
    assert len(expected) >= 35
    for options in ({"repertories": ["KENT"]}, {"mode": "single", "repertories": ["KENT"]}):
        result = run(connection, KENT[:size], **options)["remedies"]
        assert [(row["remedy"]["remedy_id"], row["coverage"]) for row in result] == expected


def test_only_verified_equivalents_count_and_links_work_both_ways(connection):
    assert [row["rubric_id"] for row in run(connection, [1])["rubrics"][0]["equivalents"]] == [101]
    assert [row["rubric_id"] for row in run(connection, [101])["rubrics"][0]["equivalents"]] == [1]
    for rubric_id in (102, 103, 104):
        assert run(connection, [rubric_id])["rubrics"][0]["equivalents"] == []
    assert run(connection, [1], repertories=["KENT"])["rubrics"][0]["equivalents"] == []


def test_plan_example_and_materia_medica_books_from_the_database(connection):
    result = run(connection, [201])["remedies"]
    assert [(row["remedy"]["abbrev"], round(row["score"], 2)) for row in result] == [
        ("Bell.", 1.25), ("Cham.", 1.25), ("Puls.", 1.25), ("Merc.", 0.33)]
    assert result[2]["per_rubric"][0]["evidence"] == {
        "KENT": {"rubric_id": 201, "grade": 2, "grade_max": 3},
        "BOERICKE_REP": {"rubric_id": 202, "grade": 2, "grade_max": 2}}
    assert [row["has_mm"] for row in result] == [[], ["BOERICKE_MM", "KENT_LECT"], [], []]
