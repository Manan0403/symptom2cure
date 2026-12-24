"""Read-only queries for the combined analysis (plan §4)."""

from __future__ import annotations

from typing import Dict, List, Sequence

EXPAND_RUBRICS_SQL = """
WITH basket AS (
    SELECT basket_id FROM unnest(%s::int[]) AS chosen(basket_id)
), expanded AS (
    SELECT basket_id, basket_id AS rubric_id FROM basket
    UNION
    SELECT basket.basket_id,
           CASE WHEN link.rubric_a = basket.basket_id THEN link.rubric_b ELSE link.rubric_a END
    FROM basket
    JOIN public.rubric_link AS link ON basket.basket_id IN (link.rubric_a, link.rubric_b)
    WHERE %s AND link.status = 'verified' AND link.relation = 'equivalent'
)
SELECT expanded.basket_id, rubric.rubric_id, book.code, rubric.path
FROM expanded
JOIN public.rubric AS rubric USING (rubric_id)
JOIN public.repertory AS book USING (repertory_id)
WHERE book.code = ANY(%s)
ORDER BY expanded.basket_id, rubric.rubric_id
"""

# Rows come back in the abbreviation order that classic ranking uses to break ties.
EVIDENCE_SQL = """
SELECT remedy.remedy_id, remedy.canonical_abbrev, remedy.full_name,
       jsonb_object_agg(mapping.rubric_id::text, mapping.grade) AS grades,
       ARRAY(SELECT DISTINCT book.code
             FROM public.mm_monograph AS monograph
             JOIN public.mm_book AS book USING (book_id)
             WHERE monograph.remedy_id = remedy.remedy_id
             ORDER BY book.code) AS has_mm
FROM public.rubric_remedy AS mapping
JOIN public.remedy AS remedy USING (remedy_id)
WHERE mapping.rubric_id = ANY(%s)
GROUP BY remedy.remedy_id, remedy.canonical_abbrev, remedy.full_name
ORDER BY remedy.canonical_abbrev
"""


class PostgresAnalysisRepository:
    def __init__(self, connection):
        self.connection = connection

    def _fetchall(self, query: str, params: tuple) -> list:
        with self.connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()

    def grade_maximums(self, codes: Sequence[str]) -> Dict[str, int]:
        rows = self._fetchall("SELECT code, grade_max FROM public.repertory WHERE code = ANY(%s)", (list(codes),))
        return {str(code): int(grade_max) for code, grade_max in rows}

    def expand_rubrics(self, rubric_ids: Sequence[int], codes: Sequence[str], follow_links: bool) -> List[dict]:
        """The chosen rubrics and, if asked, their verified equivalents, within the given repertories."""
        rows = self._fetchall(EXPAND_RUBRICS_SQL, (list(rubric_ids), follow_links, list(codes)))
        return [{"basket_id": int(row[0]), "rubric_id": int(row[1]), "repertory": str(row[2]), "path": str(row[3])}
                for row in rows]

    def evidence(self, rubric_ids: Sequence[int]) -> List[dict]:
        """Every remedy listed under these rubrics with its printed grades, in abbreviation order."""
        rows = self._fetchall(EVIDENCE_SQL, (list(rubric_ids),))
        return [{"remedy_id": int(row[0]), "abbrev": str(row[1]), "full_name": str(row[2]),
                 "grades": {int(rubric_id): int(grade) for rubric_id, grade in row[3].items()},
                 "has_mm": list(row[4])}
                for row in rows]
