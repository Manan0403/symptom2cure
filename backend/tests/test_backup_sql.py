"""Backup and restore on a real PostgreSQL. Runs only where TEST_DATABASE_URL names a local, throwaway server."""
import gzip
import os
import sys
import uuid
from pathlib import Path

import psycopg2
import pytest
from psycopg2.extensions import make_dsn, parse_dsn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "db"))
import backup  # noqa: E402

URL = os.environ.get("TEST_DATABASE_URL", "")
needs_database = pytest.mark.skipif(not URL and not os.environ.get("REQUIRE_TEST_DATABASE"), reason="needs TEST_DATABASE_URL")


def new_database():
    """A new database with the project's tables. It stays until the throwaway server goes."""
    host = parse_dsn(URL).get("host", "")
    assert host in ("localhost", "127.0.0.1") or host.startswith("/"), "Refusing: not a local test server."
    name = f"backup_{uuid.uuid4().hex}"
    admin = psycopg2.connect(URL)
    admin.autocommit = True
    with admin.cursor() as cursor:
        cursor.execute(f"CREATE DATABASE {name}")
    admin.close()
    connection = psycopg2.connect(make_dsn(URL, dbname=name))
    with connection, connection.cursor() as cursor:
        for file in sorted((ROOT / "db" / "migrations").glob("*.sql")):
            cursor.execute(file.read_text(encoding="utf-8"))
    return connection


@pytest.fixture
def databases():
    source, target = new_database(), new_database()
    with source, source.cursor() as cursor:
        # The child has the lower number, and the text has the characters that COPY must escape.
        cursor.execute("""INSERT INTO rubric (rubric_id, repertory_id, rubric_key, chapter, name, main_key, path, depth, sort_order)
                          VALUES (5, 1, 'K|b', 'C', E'tab\\there\\nline \\\\ œ', 'N', 'p', 2, 2), (9, 1, 'K|a', 'C', '', 'N', 'q', 1, 1)""")
        cursor.execute("UPDATE rubric SET parent_id = 9 WHERE rubric_id = 5")
        cursor.execute("INSERT INTO remedy (remedy_id, canonical_abbrev, full_name) VALUES (3, 'A.', 'a')")
        cursor.execute("INSERT INTO rubric_remedy VALUES (5, 3, 2)")
    yield source, target
    source.close()
    target.close()


def everything(connection):
    rows = {}
    with connection.cursor() as cursor:
        for table in backup.table_columns(cursor):
            if table == backup.HISTORY:
                continue
            cursor.execute(f"SELECT * FROM {table} ORDER BY 1, 2")
            rows[table] = cursor.fetchall()
    connection.rollback()
    return rows


@needs_database
def test_a_restored_copy_is_identical_and_can_grow(databases, tmp_path):
    source, target = databases
    manifest = backup.save(source, tmp_path / "copy")
    assert manifest["tables"]["rubric"]["rows"] == 2
    backup.restore(target, tmp_path / "copy")
    assert everything(target) == everything(source)
    with target.cursor() as cursor:
        assert backup.differences(cursor, manifest, skip={backup.HISTORY}) == []
        cursor.execute("INSERT INTO remedy (canonical_abbrev, full_name) VALUES ('B.', 'b') RETURNING remedy_id")
        assert cursor.fetchone()[0] == 4
        assert backup.differences(cursor, manifest, skip={backup.HISTORY}) == ["remedy: 1 rows in the backup, 2 now, contents differ"]


@needs_database
def test_a_database_with_other_rows_is_never_touched(databases, tmp_path):
    source, target = databases
    backup.save(source, tmp_path / "copy")
    with target, target.cursor() as cursor:
        cursor.execute("INSERT INTO remedy (remedy_id, canonical_abbrev, full_name) VALUES (77, 'Mine.', 'm')")
    before = everything(target)
    with pytest.raises(backup.BackupError, match="other rows"):
        backup.restore(target, tmp_path / "copy")
    assert everything(target) == before


@needs_database
def test_a_failed_restore_changes_nothing(databases, tmp_path, monkeypatch):
    source, target = databases
    backup.save(source, tmp_path / "copy")
    before = everything(target)
    monkeypatch.setattr(backup, "differences", lambda cursor, manifest, skip=(): ["made-up difference"])
    with pytest.raises(backup.BackupError, match="made-up"):
        backup.restore(target, tmp_path / "copy")
    assert everything(target) == before


@needs_database
@pytest.mark.parametrize("damage", ["change", "cut", "unfinished"])
def test_a_damaged_backup_is_refused(databases, tmp_path, damage):
    source, target = databases
    folder = tmp_path / "copy"
    backup.save(source, folder)
    file = folder / "remedy.copy.gz"
    if damage == "change":
        file.write_bytes(gzip.compress(b"3\tB.\ta\n"))
    elif damage == "cut":
        file.write_bytes(file.read_bytes()[:-9])
    else:
        (folder / backup.MANIFEST).rename(folder / "other.json")
    before = everything(target)
    with pytest.raises(backup.BackupError):
        backup.restore(target, folder)
    assert everything(target) == before


def test_a_backup_cannot_be_saved_in_the_repository_or_over_another(tmp_path):
    for folder in (ROOT, ROOT / "data" / "x", tmp_path):
        with pytest.raises(backup.BackupError):
            backup.save(None, folder)
