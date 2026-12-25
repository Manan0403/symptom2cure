"""Back up every table of the project database, compare a backup with it, or restore into a new database.

    python db/backup.py save FOLDER      # only reads; FOLDER must be new and outside the repo
    python db/backup.py check FOLDER     # compares the files with the database, changes nothing
    python db/backup.py restore FOLDER   # only into a new database that has had `python db/apply.py`

Nothing here removes data. A restore refuses any table that already holds other rows, and is one transaction:
either all of it is saved or nothing changes. The connection is the one that apply.py uses.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply import read_db_url  # noqa: E402

MANIFEST = "manifest.json"
HISTORY = "schema_migrations"  # every database records its own dates here


class BackupError(RuntimeError):
    pass


def quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def table_columns(cursor) -> Dict[str, List[str]]:
    """{table: columns}, without columns that the database calculates itself."""
    cursor.execute("""
        SELECT c.table_name, c.column_name FROM information_schema.columns AS c
        JOIN information_schema.tables AS t USING (table_schema, table_name)
        WHERE c.table_schema = 'public' AND t.table_type = 'BASE TABLE' AND c.is_generated = 'NEVER'
        ORDER BY c.table_name, c.ordinal_position""")
    tables: Dict[str, List[str]] = {}
    for table, column in cursor.fetchall():
        tables.setdefault(table, []).append(column)
    return tables


def parents_first(cursor, tables) -> List[str]:
    """Order the tables so that each one comes after the tables it refers to."""
    cursor.execute("""
        SELECT child.relname, parent.relname FROM pg_constraint AS link
        JOIN pg_class AS child ON child.oid = link.conrelid JOIN pg_class AS parent ON parent.oid = link.confrelid
        WHERE link.contype = 'f' AND link.connamespace = 'public'::regnamespace AND child.oid <> parent.oid""")
    needs = {table: set() for table in tables}
    for child, parent in cursor.fetchall():
        if child in needs and parent in needs:
            needs[child].add(parent)
    ordered: List[str] = []
    while needs:
        ready = sorted(table for table, parents in needs.items() if parents <= set(ordered))
        if not ready:
            raise BackupError("Tables refer to each other in a circle: " + ", ".join(sorted(needs)))
        ordered += ready
        needs = {table: parents for table, parents in needs.items() if table not in ready}
    return ordered


class Digest:
    """Collects COPY output: row count and a checksum, and the data itself if a file is given."""

    def __init__(self, target=None):
        self.target, self.rows, self.hash = target, 0, hashlib.sha256()

    def write(self, data) -> int:
        data = data.encode("utf-8") if isinstance(data, str) else data
        self.rows += data.count(b"\n")  # COPY writes a line break inside a value as \\n
        self.hash.update(data)
        if self.target:
            self.target.write(data)
        return len(data)


def copy_out(cursor, table: str, columns: List[str], target=None) -> dict:
    cursor.execute("""
        SELECT a.attname FROM pg_index AS i JOIN pg_attribute AS a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
        WHERE i.indisprimary AND i.indrelid = ('public.' || quote_ident(%s))::regclass
        ORDER BY array_position(i.indkey::int[], a.attnum::int)""", (table,))
    key = [row[0] for row in cursor.fetchall()] or columns
    names = ", ".join(map(quoted, columns))
    digest = Digest(target)
    cursor.copy_expert(f"COPY (SELECT {names} FROM public.{quoted(table)} ORDER BY {', '.join(map(quoted, key))}) TO STDOUT", digest)
    return {"columns": columns, "rows": digest.rows, "sha256": digest.hash.hexdigest()}


def save(connection, folder: Path) -> dict:
    folder = folder.expanduser().resolve()
    if folder == REPO_ROOT or REPO_ROOT in folder.parents:
        raise BackupError("Choose a folder outside the repository, so the backup cannot be committed.")
    if folder.exists():
        raise BackupError(f"{folder} already exists. Choose a new folder.")
    connection.set_session(isolation_level="REPEATABLE READ", readonly=True)  # one moment for all tables
    with connection.cursor() as cursor:
        cursor.execute("SET LOCAL statement_timeout = '10min'")
        columns = table_columns(cursor)
        order = parents_first(cursor, columns)
        if not order:
            raise BackupError("The database has no tables.")
        folder.mkdir(parents=True, mode=0o700)
        manifest = {"created": datetime.now(timezone.utc).isoformat(), "order": order, "tables": {}}
        for table in order:
            with gzip.open(folder / f"{table}.copy.gz", "wb") as target:
                manifest["tables"][table] = copy_out(cursor, table, columns[table], target)
    connection.rollback()
    # Written last: a folder without it is an unfinished backup.
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def read_manifest(folder: Path) -> dict:
    """The manifest, after checking that every file is complete and unchanged."""
    path = folder.expanduser() / MANIFEST
    if not path.exists():
        raise BackupError(f"{folder} is not a finished backup.")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    for table, saved in manifest["tables"].items():
        digest = Digest()
        try:
            with gzip.open(path.parent / f"{table}.copy.gz", "rb") as source:
                for block in iter(lambda: source.read(1 << 20), b""):
                    digest.write(block)
        except (OSError, EOFError) as error:
            raise BackupError(f"{table}: the file cannot be read ({error}).")
        if digest.hash.hexdigest() != saved["sha256"]:
            raise BackupError(f"{table}: the file has changed since the backup.")
    return manifest


def migrations_in(folder: Path, manifest: dict) -> set:
    place = manifest["tables"][HISTORY]["columns"].index("version")
    with gzip.open(folder / f"{HISTORY}.copy.gz", "rt", encoding="utf-8") as source:
        return {line.rstrip("\n").split("\t")[place] for line in source}


def differences(cursor, manifest: dict, skip=()) -> List[str]:
    """Tables whose present contents are not exactly those of the backup."""
    present = table_columns(cursor)
    found = [f"{table}: not in the backup" for table in sorted(set(present) - set(manifest["tables"]))]
    for table, saved in manifest["tables"].items():
        if table in skip:
            continue
        if present.get(table) != saved["columns"]:
            found.append(f"{table}: the table is missing or has other columns")
            continue
        now = copy_out(cursor, table, saved["columns"])
        if now != saved:
            found.append(f"{table}: {saved['rows']} rows in the backup, {now['rows']} now, contents differ")
    return found


def restore(connection, folder: Path) -> dict:
    folder = folder.expanduser()
    manifest = read_manifest(folder)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL statement_timeout = '30min'")
            if set(table_columns(cursor)) != set(manifest["tables"]):
                raise BackupError("The database does not have the same tables as the backup. Run db/apply.py first.")
            cursor.execute(f"SELECT version FROM public.{HISTORY}")
            if {row[0] for row in cursor.fetchall()} != migrations_in(folder, manifest):
                raise BackupError("The database has other migrations than the backup.")
            for table in manifest["order"]:
                if table == HISTORY:
                    continue
                saved = manifest["tables"][table]
                now = copy_out(cursor, table, saved["columns"])
                if now["rows"] and now != saved:
                    raise BackupError(f"{table} already holds other rows. Restore into a new database.")
                if not now["rows"]:  # the migrations fill a few small tables themselves
                    with gzip.open(folder / f"{table}.copy.gz", "rb") as source:
                        cursor.copy_expert(f"COPY public.{quoted(table)} ({', '.join(map(quoted, saved['columns']))}) FROM STDIN", source)
                for column in saved["columns"]:
                    cursor.execute("SELECT pg_get_serial_sequence(%s, %s)", (f"public.{quoted(table)}", column))
                    sequence = cursor.fetchone()[0]
                    if sequence:
                        cursor.execute(f"""SELECT setval(%s, COALESCE(max({quoted(column)}), 1), max({quoted(column)}) IS NOT NULL)
                                           FROM public.{quoted(table)}""", (sequence,))
            wrong = differences(cursor, manifest, skip={HISTORY})
            if wrong:
                raise BackupError("Restored data does not match the backup: " + "; ".join(wrong))
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    return manifest


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["save", "check", "restore"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    url = read_db_url()
    if not url:
        raise SystemExit("No database URL. See db/apply.py.")
    import psycopg2

    connection = psycopg2.connect(url)
    try:
        if args.action == "save":
            manifest = save(connection, args.folder)
        elif args.action == "restore":
            manifest = restore(connection, args.folder)
        else:
            manifest = read_manifest(args.folder)
            connection.set_session(isolation_level="REPEATABLE READ", readonly=True)
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL statement_timeout = '10min'")
                wrong = differences(cursor, manifest)
            if wrong:
                raise BackupError("The database differs from the backup:\n  " + "\n  ".join(wrong))
    except BackupError as error:
        raise SystemExit(f"FAILED: {error}")
    finally:
        connection.close()
    for table in manifest["order"]:
        print(f"{table:22}{manifest['tables'][table]['rows']:>9} rows")
    print({"save": "Backup saved.", "check": "The backup and the database match exactly.", "restore": "Restored and compared: exact match."}[args.action])
    return 0


if __name__ == "__main__":
    sys.exit(main())
