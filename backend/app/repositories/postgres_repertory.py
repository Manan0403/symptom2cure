"""Queries against the new multi-repertory PostgreSQL schema."""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence


SINGLE_REPERTORY_RANKING_SQL = """
WITH selected AS (
    SELECT rubric_id, name, path, sort_order
    FROM public.rubric
    WHERE rubric_id = ANY(%s) AND repertory_id = %s
), selected_total AS (
    SELECT count(*)::int AS total FROM selected
)
SELECT remedy.remedy_id,
       remedy.canonical_abbrev AS abbreviation,
       remedy.full_name,
       count(*)::int AS coverage_count,
       (count(*)::double precision / %s) * 100.0 AS coverage_pct,
       sum(COALESCE((%s::jsonb ->> rubric_remedy.grade::text)::double precision,
                    rubric_remedy.grade::double precision)) AS total_score,
       string_agg(selected.name || ' (g.' || rubric_remedy.grade::text || ')', ', '
                  ORDER BY selected.sort_order, selected.rubric_id) AS details,
       jsonb_object_agg(selected.rubric_id::text, rubric_remedy.grade
                        ORDER BY selected.sort_order, selected.rubric_id) AS grid_vals,
       mm_summary.body_text AS materia_summary
FROM selected
JOIN public.rubric_remedy AS rubric_remedy USING (rubric_id)
JOIN public.remedy AS remedy USING (remedy_id)
LEFT JOIN LATERAL (
    SELECT CASE WHEN length(section.body_text) > 360
                THEN regexp_replace(left(section.body_text, 360), '\\s+\\S*$', '') || '…'
                ELSE section.body_text END AS body_text
    FROM public.mm_monograph AS monograph
    JOIN public.mm_book AS book USING (book_id)
    JOIN public.mm_section AS section USING (monograph_id)
    WHERE monograph.remedy_id = remedy.remedy_id AND book.code = 'BOERICKE_MM'
    ORDER BY CASE section.section_key WHEN 'general' THEN 0 WHEN 'mind' THEN 1 ELSE 2 END,
             section.ordinal
    LIMIT 1
) AS mm_summary ON true
CROSS JOIN selected_total
WHERE selected_total.total > 0
GROUP BY remedy.remedy_id, remedy.canonical_abbrev, remedy.full_name, mm_summary.body_text
ORDER BY coverage_count DESC, total_score DESC, remedy.canonical_abbrev ASC
"""


RUBRIC_SEARCH_SQL = r"""
WITH input AS (
    SELECT lower(trim(%s)) AS query,
           plainto_tsquery('simple', trim(%s)) AS query_tokens,
           position(' ' in lower(trim(%s))) > 0 AS is_multi
), candidates AS (
    SELECT rubric.rubric_id,
           repertory.code AS repertory_code,
           rubric.chapter,
           rubric.name,
           rubric.path,
           rubric.depth,
           rubric.sort_order,
           input.query,
           CASE
               WHEN lower(rubric.path) = input.query OR lower(rubric.name) = input.query THEN 4
               WHEN rubric.path ILIKE %s ESCAPE E'\\'
                 OR rubric.name ILIKE %s ESCAPE E'\\' THEN 3
               WHEN rubric.path ILIKE %s ESCAPE E'\\'
                 OR rubric.name ILIKE %s ESCAPE E'\\'
                 OR to_tsvector('simple', rubric.path) @@ input.query_tokens THEN 2
               ELSE 1
           END AS match_rank
    FROM public.rubric AS rubric
    JOIN public.repertory AS repertory USING (repertory_id)
    CROSS JOIN input
    WHERE repertory.code = %s
      AND (
          lower(rubric.name) OPERATOR(extensions.%%>>) input.query
          OR lower(rubric.name) LIKE %s ESCAPE E'\\'
          OR (input.is_multi AND (
              rubric.path ILIKE %s ESCAPE E'\\'
              OR to_tsvector('simple', rubric.path) @@ input.query_tokens
          ))
      )
)
SELECT candidates.rubric_id,
       candidates.repertory_code,
       candidates.chapter,
       candidates.name,
       candidates.path,
       candidates.depth,
       candidates.sort_order,
       candidates.match_rank,
       CASE
           WHEN candidates.match_rank > 1 THEN 1.0
           WHEN position(' ' in candidates.query) > 0
             THEN extensions.strict_word_similarity(candidates.query, candidates.path)
           ELSE extensions.strict_word_similarity(candidates.query, lower(candidates.name))
       END AS match_score
FROM candidates
ORDER BY candidates.match_rank DESC, match_score DESC,
         length(candidates.path), candidates.path, candidates.sort_order
LIMIT %s
"""


class PostgresRepertoryRepository:
    """Single-query ranking on the natural-grade schema.

    `grade_weights` is keyed by natural grade (Kent: 1 plain, 2 italic, 3 bold). The
    default weight is the grade itself, which preserves the legacy 3/2/1 points after
    the ingestion conversion `new_grade = 4 - old_grade`.
    """

    def __init__(self, connection):
        self.connection = connection

    def _fetchall(self, query: str, params: tuple) -> list:
        cur = self.connection.cursor()
        try:
            cur.execute(query, params)
            return cur.fetchall()
        finally:
            cur.close()

    def repertory(self, repertory_code: str) -> Optional[dict]:
        rows = self._fetchall(
            """SELECT repertory_id, code, title, author, year, grade_max,
                      grade_labels, attribution
               FROM public.repertory WHERE code = %s""",
            (repertory_code.upper(),),
        )
        if not rows:
            return None
        row = rows[0]
        return {"repertory_id": int(row[0]), "code": str(row[1]), "title": str(row[2]),
                "author": str(row[3]), "year": row[4], "grade_max": int(row[5]),
                "grade_labels": row[6], "attribution": str(row[7])}

    def repertory_status(self, repertory_code: str) -> Optional[dict]:
        rows = self._fetchall(
            """SELECT book.code, book.title, book.grade_max, book.grade_labels, book.attribution,
                      (SELECT count(*)::int FROM public.rubric AS rubric
                       WHERE rubric.repertory_id = book.repertory_id) AS total_rubrics,
                      (SELECT count(DISTINCT alias.remedy_id)::int FROM public.remedy_alias AS alias
                       WHERE alias.source_code = book.code) AS total_remedies,
                      (SELECT count(*)::int FROM public.rubric_remedy AS mapping
                       JOIN public.rubric AS rubric USING (rubric_id)
                       WHERE rubric.repertory_id = book.repertory_id) AS total_mappings,
                      (SELECT count(DISTINCT mapping.remedy_id)::int
                       FROM public.rubric_remedy AS mapping
                       JOIN public.rubric AS rubric USING (rubric_id)
                       WHERE rubric.repertory_id = book.repertory_id) AS linked_remedies
               FROM public.repertory AS book
               WHERE book.code = %s""",
            (repertory_code.upper(),),
        )
        if not rows:
            return None
        row = rows[0]
        return {"code": str(row[0]), "title": str(row[1]), "grade_max": int(row[2]),
                "grade_labels": row[3], "attribution": str(row[4]),
                "total_rubrics": int(row[5]), "total_remedies": int(row[6]),
                "total_mappings": int(row[7]), "linked_remedies": int(row[8]), "connected": True,
                "mode_label": "PostgreSQL repertory database"}

    def chapters(self, repertory_code: str) -> List[dict]:
        rows = self._fetchall(
            """SELECT rubric.rubric_id, rubric.name, rubric.parent_id, rubric.path,
                      EXISTS (SELECT 1 FROM public.rubric AS child
                              WHERE child.parent_id = rubric.rubric_id) AS has_children
               FROM public.rubric AS rubric
               JOIN public.repertory AS book USING (repertory_id)
               WHERE book.code = %s AND rubric.depth = 0
               ORDER BY rubric.sort_order, rubric.rubric_id""",
            (repertory_code.upper(),),
        )
        return [self._rubric_row(row) for row in rows]

    def children(self, repertory_code: str, parent_id: int) -> List[dict]:
        rows = self._fetchall(
            """SELECT rubric.rubric_id, rubric.name, rubric.parent_id, rubric.path,
                      EXISTS (SELECT 1 FROM public.rubric AS child
                              WHERE child.parent_id = rubric.rubric_id) AS has_children
               FROM public.rubric AS rubric
               JOIN public.repertory AS book USING (repertory_id)
               WHERE book.code = %s AND rubric.parent_id = %s
               ORDER BY rubric.sort_order, rubric.rubric_id""",
            (repertory_code.upper(), int(parent_id)),
        )
        return [self._rubric_row(row) for row in rows]

    def rubric(self, repertory_code: str, rubric_id: int) -> Optional[dict]:
        rows = self._fetchall(
            """SELECT rubric.rubric_id, rubric.name, rubric.parent_id, rubric.path,
                      EXISTS (SELECT 1 FROM public.rubric AS child
                              WHERE child.parent_id = rubric.rubric_id) AS has_children
               FROM public.rubric AS rubric
               JOIN public.repertory AS book USING (repertory_id)
               WHERE book.code = %s AND rubric.rubric_id = %s""",
            (repertory_code.upper(), int(rubric_id)),
        )
        return self._rubric_row(rows[0]) if rows else None

    @staticmethod
    def _rubric_row(row) -> dict:
        return {"rubric_id": int(row[0]), "name": str(row[1]),
                "parent_id": int(row[2]) if row[2] is not None else None,
                "path": str(row[3]), "has_children": bool(row[4])}

    def remedy(self, remedy_id: int) -> Optional[dict]:
        rows = self._fetchall(
            """SELECT remedy.remedy_id, remedy.canonical_abbrev, remedy.full_name,
                      remedy.common_name, remedy.kingdom,
                      EXISTS (SELECT 1 FROM public.mm_monograph AS monograph
                              WHERE monograph.remedy_id = remedy.remedy_id) AS has_materia_medica,
                      (SELECT CASE WHEN length(section.body_text) > 360
                                   THEN regexp_replace(left(section.body_text, 360), '\\s+\\S*$', '') || '…'
                                   ELSE section.body_text END
                       FROM public.mm_monograph AS monograph
                       JOIN public.mm_book AS book USING (book_id)
                       JOIN public.mm_section AS section USING (monograph_id)
                       WHERE monograph.remedy_id = remedy.remedy_id AND book.code = 'BOERICKE_MM'
                       ORDER BY CASE section.section_key WHEN 'general' THEN 0 WHEN 'mind' THEN 1 ELSE 2 END,
                                section.ordinal LIMIT 1) AS materia_summary
               FROM public.remedy AS remedy WHERE remedy.remedy_id = %s""",
            (int(remedy_id),),
        )
        if not rows:
            return None
        row = rows[0]
        return {"remedy_id": int(row[0]), "abbreviation": str(row[1]),
                "full_name": str(row[2]), "common_name": row[3], "kingdom": row[4],
                "has_materia_medica": bool(row[5]), "materia_summary": row[6]}

    def rank_single(
        self,
        rubric_ids: Sequence[int],
        grade_weights: Optional[Dict[int, float]] = None,
        repertory_id: int = 1,
    ) -> List[dict]:
        ids = [int(rubric_id) for rubric_id in rubric_ids]
        if not ids:
            return []

        weights = {str(int(grade)): float(weight)
                   for grade, weight in (grade_weights or {}).items()}
        cur = self.connection.cursor()
        try:
            cur.execute(SINGLE_REPERTORY_RANKING_SQL,
                        (ids, int(repertory_id), len(ids), json.dumps(weights)))
            rows = cur.fetchall()
        finally:
            cur.close()

        return [
            {
                "remedy_id": int(row[0]),
                "abbreviation": str(row[1]),
                "full_name": str(row[2]),
                "coverage": f"{int(row[3])}/{len(ids)}",
                "coverage_count": int(row[3]),
                "coverage_pct": float(row[4]),
                "total_score": float(row[5]),
                "details": str(row[6]),
                "grid_vals": {int(key): int(value) for key, value in row[7].items()},
                "materia_summary": row[8],
            }
            for row in rows
        ]

    def search_rubrics(self, query: str, repertory_code: str = "KENT",
                       limit: int = 50) -> List[dict]:
        """Search by exact, prefix, contains/token, then indexed fuzzy rubric-name match."""
        params = self.search_params(query, repertory_code, limit)
        if params is None:
            return []
        cur = self.connection.cursor()
        try:
            cur.execute(RUBRIC_SEARCH_SQL, params)
            rows = cur.fetchall()
        finally:
            cur.close()
        return [
            {
                "rubric_id": int(row[0]),
                "repertory_code": str(row[1]),
                "chapter": str(row[2]),
                "name": str(row[3]),
                "path": str(row[4]),
                "depth": int(row[5]),
                "sort_order": int(row[6]),
                "match_rank": int(row[7]),
                "score": round(float(row[8]) * 100, 2),
            }
            for row in rows
        ]

    @staticmethod
    def search_params(query: str, repertory_code: str = "KENT", limit: int = 50):
        normalized = " ".join(query.split()).lower()
        if not normalized:
            return None
        safe_pattern = normalized.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return (
            normalized, normalized, normalized,
            safe_pattern + "%", safe_pattern + "%",
            "%" + safe_pattern + "%", "%" + safe_pattern + "%",
            repertory_code.upper(),
            "%" + safe_pattern + "%",
            "%" + safe_pattern + "%",
            max(1, min(int(limit), 100)),
        )
