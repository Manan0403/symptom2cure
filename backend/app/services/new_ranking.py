"""Use cases for ranking against the new natural-grade repertory tables."""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from ..repositories.postgres_repertory import PostgresRepertoryRepository


def repertorize_single(
    repository: PostgresRepertoryRepository,
    rubric_ids: Sequence[int],
    grade_weights: Optional[Dict[int, float]] = None,
    repertory_id: int = 1,
) -> dict:
    """Rank remedies for one repertory and return per-rubric grid evidence for the UI."""
    weights = ({1: 1.0, 2: 2.0, 3: 3.0} if grade_weights is None
               else {int(grade): float(weight) for grade, weight in grade_weights.items()})
    rows = repository.rank_single(rubric_ids, weights, repertory_id)
    return {
        "remedies": rows,
        "rubrics": list(rubric_ids),
        "total_selected": len(rubric_ids),
        "weights_used": weights,
    }
