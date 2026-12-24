"""Tests for db/apply.py helpers that need no database. (The full apply / re-apply / rollback
cycle was checked against PostgreSQL 16 and Supabase when 001/002 were written.)"""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("db_apply", REPO / "db" / "apply.py")
db_apply = importlib.util.module_from_spec(spec)
spec.loader.exec_module(db_apply)


def test_env_var_wins(monkeypatch):
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://from-env")
    assert db_apply.read_db_url() == "postgresql://from-env"


def test_reads_dotenv_file(monkeypatch, tmp_path):
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
    (tmp_path / ".env").write_text('# comment\nOTHER=1\nSUPABASE_DB_URL="postgresql://u:p@h:5432/db"\n')
    monkeypatch.setattr(db_apply, "REPO_ROOT", tmp_path)
    assert db_apply.read_db_url() == "postgresql://u:p@h:5432/db"


def test_migrations_are_numbered_and_record_themselves():
    files = db_apply.migration_files()
    assert [f.name[:3] for f in files] == [f"{i:03d}" for i in range(1, len(files) + 1)]
    for f in files:
        assert f"'{f.stem}'" in f.read_text(encoding="utf-8"), f"{f.name} must INSERT its own version"
