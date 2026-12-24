"""Import of reviewed links on a real PostgreSQL. Runs only where TEST_DATABASE_URL names a local, empty one."""
import os
from pathlib import Path

import psycopg2
import pytest
from psycopg2.extensions import parse_dsn

from pipeline.concordance.import_links import InvalidFile, import_answers

URL = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL and not os.environ.get("REQUIRE_TEST_DATABASE"), reason="needs TEST_DATABASE_URL")
MIGRATIONS = Path(__file__).resolve().parents[2] / "db" / "migrations"


@pytest.fixture
def cursor():
    host = parse_dsn(URL).get("host", "")
    assert host in ("localhost", "127.0.0.1") or host.startswith("/"), "Refusing: not a local test database."
    connection = psycopg2.connect(URL)
    with connection.cursor() as cursor:
        cursor.execute("SELECT to_regclass('public.repertory')")
        assert cursor.fetchone()[0] is None, "Refusing: this database is not empty."
        for file in sorted(MIGRATIONS.glob("*.sql")):
            cursor.execute(file.read_text(encoding="utf-8"))
        for rubric_id, book, key in ((1, 1, "KENT|A"), (2, 2, "BOERICKE_REP|A"), (3, 2, "BOERICKE_REP|B")):
            cursor.execute("""INSERT INTO public.rubric (rubric_id, repertory_id, rubric_key, chapter, name, main_key, path, depth, sort_order)
                              VALUES (%s, %s, %s, 'C', 'n', 'N', %s, 1, 1)""", (rubric_id, book, key, key))
        yield cursor
    connection.rollback()
    connection.close()


def answer(boericke, relation, kent="KENT|A"):
    return {"kent_key": kent, "boericke_key": boericke, "relation": relation, "reviewed_by": "Dr Test",
            "reviewed_on": "2026-12-25", "note": ""}


def stored(cursor):
    cursor.execute("SELECT rubric_a, rubric_b, relation, status, method, reviewed_by FROM public.rubric_link ORDER BY rubric_b")
    return cursor.fetchall()


def test_answers_replace_suggestions_and_a_second_import_changes_nothing(cursor):
    cursor.execute("INSERT INTO public.rubric_link (rubric_a, rubric_b, relation, status, method) VALUES (1, 2, 'related', 'candidate', 'auto-v1')")
    rows = [answer("BOERICKE_REP|A", "equivalent"), answer("BOERICKE_REP|B", "rejected"), answer("", "note", "KENT|X")]
    expected = [(1, 2, "equivalent", "verified", "manual", "Dr Test"), (1, 3, "related", "rejected", "manual", "Dr Test")]
    for _ in range(2):
        assert import_answers(cursor.connection, rows) == 2
        assert stored(cursor) == expected


def test_changed_mind_withdraws_the_earlier_link(cursor):
    import_answers(cursor.connection, [answer("BOERICKE_REP|A", "equivalent"), answer("BOERICKE_REP|B", "equivalent")])
    import_answers(cursor.connection, [answer("", "note")])
    assert [row[3] for row in stored(cursor)] == ["verified", "verified"]
    import_answers(cursor.connection, [answer("BOERICKE_REP|B", "equivalent")])
    assert [row[3] for row in stored(cursor)] == ["rejected", "verified"]
    import_answers(cursor.connection, [answer("", "none")])
    assert [row[3] for row in stored(cursor)] == ["rejected", "rejected"]


def test_an_unknown_entry_stops_the_whole_import(cursor):
    with pytest.raises(InvalidFile, match="BOERICKE_REP.GONE"):
        import_answers(cursor.connection, [answer("BOERICKE_REP|A", "equivalent"), answer("BOERICKE_REP|GONE", "equivalent")])
    assert stored(cursor) == []
