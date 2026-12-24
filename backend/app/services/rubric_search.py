"""Use cases for searching repertory rubrics in the new schema."""

from __future__ import annotations

from typing import List

from ..repositories.postgres_repertory import PostgresRepertoryRepository


def search_rubrics(repository: PostgresRepertoryRepository, query: str,
                   repertory_code: str = "KENT", limit: int = 50) -> List[dict]:
    """Return exact/prefix/contains/token/fuzzy matches for one repertory."""
    return repository.search_rubrics(query, repertory_code, limit)
