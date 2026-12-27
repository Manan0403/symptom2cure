"""Correction and undo on a real PostgreSQL. Runs only where TEST_DATABASE_URL names a local, empty one."""
import json

import pytest

from pipeline.load.boericke_names_to_db import Refused, check, compare, reverse, stored, write
from pipeline.tests.test_import_links_sql import cursor, pytestmark  # noqa: F401  (same guarded test database)

A, B = "BOERICKE_REP|A", "BOERICKE_REP|B"


@pytest.fixture
def book(cursor):  # noqa: F811
    cursor.execute("INSERT INTO public.remedy (canonical_abbrev, full_name) VALUES ('Squil.', 'Squilla'), ('Sulph.', 'Sulphur')")
    cursor.execute("""INSERT INTO public.rubric_remedy (rubric_id, remedy_id, grade)
        SELECT rubric_id, remedy_id, 2 FROM public.rubric, public.remedy WHERE canonical_abbrev = 'Squil.'""")
    cursor.execute("UPDATE public.rubric SET remedy_count = 1")
    cursor.execute("""INSERT INTO public.remedy_alias (remedy_id, source_code, alias, alias_norm)
        SELECT remedy_id, 'BOERICKE_REP', name || '.', lower(name) FROM public.remedy, unnest(ARRAY['Sul', 'X']) AS name
        WHERE canonical_abbrev = 'Squil.'""")
    cursor.execute("""INSERT INTO public.mm_monograph (book_id, remedy_id, title, sort_order)
        SELECT book_id, remedy_id, 'NEWONE', 1 FROM public.mm_book, public.remedy
        WHERE code = 'BOERICKE_MM' AND canonical_abbrev = 'Squil.'""")
    assert cursor.rowcount == 1
    return cursor


WANT = {"links": {(A, "Sulph."): 2, (A, "Squil."): 1, (B, "New."): 2},
        "aliases": {("BOERICKE_REP", "sul"): ("Sul.", "Sulph."), ("BOERICKE_REP", "new"): ("New.", "New."), ("BOERICKE_REP", "x"): None},
        "names": {"New.": "New One"}, "monographs": {"NEWONE": "New."}, "printed": {"sul": {A}, "new": {B}, "x": {B}}}


def kent(cursor):  # noqa: F811
    cursor.execute("SELECT * FROM public.rubric_remedy WHERE rubric_id = 1")
    return cursor.fetchall()


def test_correct_check_and_undo(book):
    before, kent_before = stored(book), kent(book)
    change = compare(WANT, before)
    write(book, change)
    check(book, change, before)
    assert stored(book)["links"] == WANT["links"] and kent(book) == kent_before
    book.execute("SELECT remedy_count FROM public.rubric ORDER BY rubric_id")
    assert book.fetchall() == [(1,), (2,), (1,)]
    corrected = stored(book)
    assert compare(WANT, corrected) == {"remedies": [], "aliases": [], "links": [], "monographs": []}

    undo = json.loads(json.dumps(reverse(change)))
    write(book, undo)
    check(book, undo, corrected)
    assert stored(book) == before


def test_a_database_that_moved_on_is_refused(book):
    change = compare(WANT, stored(book))
    book.execute("UPDATE public.rubric_remedy SET grade = 1 WHERE rubric_id = 3")
    with pytest.raises(Refused, match="link changes fitted"):
        write(book, change)


def test_a_result_that_differs_from_the_plan_is_refused(book):
    before = stored(book)
    change = compare(WANT, before)
    write(book, change)
    book.execute("""INSERT INTO public.rubric_remedy (rubric_id, remedy_id, grade)
        SELECT 3, remedy_id, 1 FROM public.remedy WHERE canonical_abbrev = 'Sulph.'""")
    with pytest.raises(Refused, match="differs from the plan in links"):
        check(book, change, before)
