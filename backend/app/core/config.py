"""Application settings, read once from the environment or the repository's .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    db_url: str
    frontend_dist: Path


def _database_url() -> str:
    value = os.environ.get("SUPABASE_DB_URL", "").strip()
    if value:
        return value
    env_file = REPO_ROOT / ".env"
    if not env_file.is_file():
        return ""
    for line in env_file.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == "SUPABASE_DB_URL":
            return value.strip().strip("\"'")
    return ""


def load_settings() -> Settings:
    return Settings(
        db_url=_database_url(),
        frontend_dist=REPO_ROOT / "frontend" / "dist",
    )
