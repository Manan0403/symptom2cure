"""Read-only queries for the Materia Medica and remedy reference API."""
from __future__ import annotations

from typing import Optional, Sequence


class PostgresMateriaMedicaRepository:
    def __init__(self, connection):
        self.connection = connection

    def _fetchall(self, sql: str, params: tuple = ()) -> list:
        cur = self.connection.cursor()
        try:
            cur.execute(sql, params)
            return cur.fetchall()
        finally:
            cur.close()

    def books(self) -> list[dict]:
        rows = self._fetchall("""SELECT b.book_id,b.code,b.title,b.author,b.year,b.edition,b.source_url,
                    b.attribution,b.has_sections,count(m.monograph_id)::int
                 FROM public.mm_book b LEFT JOIN public.mm_monograph m USING(book_id)
                 GROUP BY b.book_id ORDER BY b.book_id""")
        return [dict(zip(("book_id","code","title","author","year","edition","source_url",
                          "attribution","has_sections","monograph_count"), r)) for r in rows]

    def has_book(self, code: str) -> bool:
        return bool(self._fetchall("SELECT 1 FROM public.mm_book WHERE code=%s", (code.upper(),)))

    def book_index(self, code: str, letter: Optional[str] = None) -> list[dict]:
        rows = self._fetchall("""SELECT m.monograph_id,m.remedy_id,r.canonical_abbrev,m.title,m.common_name,m.sort_order
                 FROM public.mm_monograph m JOIN public.mm_book b USING(book_id)
                 LEFT JOIN public.remedy r USING(remedy_id)
                 WHERE b.code=%s AND (%s IS NULL OR upper(m.title) LIKE upper(%s) || '%%')
                 ORDER BY m.sort_order,m.title""", (code.upper(), letter, letter))
        return [dict(zip(("monograph_id","remedy_id","abbreviation","title","common_name","sort_order"), r)) for r in rows]

    def monographs_for_remedy(self, remedy_id: int, books: Optional[Sequence[str]] = None) -> list[dict]:
        rows = self._fetchall("""SELECT m.monograph_id,b.code,b.title,b.attribution,r.remedy_id,r.canonical_abbrev,
                    m.title,m.common_name,m.source_url,
                    COALESCE(jsonb_agg(jsonb_build_object('section_key',s.section_key,
                      'section_title',s.section_title,'ordinal',s.ordinal,'body_html',s.body_html,
                      'body_text',s.body_text) ORDER BY s.ordinal) FILTER(WHERE s.section_id IS NOT NULL),'[]'::jsonb)
                 FROM public.mm_monograph m JOIN public.mm_book b USING(book_id)
                 LEFT JOIN public.remedy r USING(remedy_id) LEFT JOIN public.mm_section s USING(monograph_id)
                 WHERE m.remedy_id=%s AND (%s IS NULL OR b.code=ANY(%s))
                 GROUP BY m.monograph_id,b.book_id,r.remedy_id ORDER BY b.book_id,m.sort_order""",
                 (int(remedy_id), list(books) if books else None, list(books) if books else None))
        cols = ("monograph_id","book_code","book_title","attribution","remedy_id","abbreviation","title","common_name","source_url","sections")
        return [dict(zip(cols, row)) for row in rows]

    def monograph_by_title(self, code: str, title: str) -> Optional[dict]:
        rows = self._fetchall("""SELECT m.monograph_id,b.code,b.title,b.attribution,r.remedy_id,r.canonical_abbrev,
                    m.title,m.common_name,m.source_url,
                    COALESCE(jsonb_agg(jsonb_build_object('section_key',s.section_key,
                      'section_title',s.section_title,'ordinal',s.ordinal,'body_html',s.body_html,
                      'body_text',s.body_text) ORDER BY s.ordinal) FILTER(WHERE s.section_id IS NOT NULL),'[]'::jsonb)
                 FROM public.mm_monograph m JOIN public.mm_book b USING(book_id)
                 LEFT JOIN public.remedy r USING(remedy_id) LEFT JOIN public.mm_section s USING(monograph_id)
                 WHERE b.code=%s AND m.title=%s
                 GROUP BY m.monograph_id,b.book_id,r.remedy_id""", (code.upper(), title))
        if not rows:
            return None
        cols = ("monograph_id","book_code","book_title","attribution","remedy_id","abbreviation","title","common_name","source_url","sections")
        return dict(zip(cols, rows[0]))

    def search_mm(self, query: str, books: Optional[Sequence[str]], sections: Optional[Sequence[str]],
                  limit: int, offset: int) -> list[dict]:
        rows = self._fetchall("""WITH q AS (SELECT websearch_to_tsquery('english',%s) AS tsq)
                 SELECT m.monograph_id,m.remedy_id,r.canonical_abbrev,r.full_name,m.title,b.code,b.title,
                        s.section_key,s.section_title,
                        ts_headline('english',s.body_text,q.tsq,'MaxWords=28,MinWords=12,ShortWord=2,MaxFragments=2'),
                        ts_rank_cd(s.tsv,q.tsq)::float
                 FROM q JOIN public.mm_section s ON s.tsv @@ q.tsq
                 JOIN public.mm_monograph m USING(monograph_id) JOIN public.mm_book b USING(book_id)
                 LEFT JOIN public.remedy r USING(remedy_id)
                 WHERE (%s IS NULL OR b.code=ANY(%s)) AND (%s IS NULL OR s.section_key=ANY(%s))
                 ORDER BY ts_rank_cd(s.tsv,q.tsq) DESC,b.book_id,m.sort_order,s.ordinal
                 LIMIT %s OFFSET %s""",
                 (query, list(books) if books else None, list(books) if books else None,
                  list(sections) if sections else None, list(sections) if sections else None,
                  int(limit), int(offset)))
        cols = ("monograph_id","remedy_id","abbreviation","remedy_name","monograph_title","book_code",
                "book_title","section_key","section_title","headline","rank")
        return [dict(zip(cols, row)) for row in rows]

    def compare(self, remedy_ids: Sequence[int], books: Optional[Sequence[str]],
                book: Optional[str], sections: Optional[Sequence[str]]) -> list[dict]:
        rows = self._fetchall("""SELECT r.remedy_id,r.canonical_abbrev,r.full_name,b.code,m.title,
                    s.section_key,s.section_title,s.body_html,s.body_text,s.ordinal
                 FROM public.remedy r JOIN public.mm_monograph m USING(remedy_id)
                 JOIN public.mm_book b USING(book_id) LEFT JOIN public.mm_section s USING(monograph_id)
                 WHERE r.remedy_id=ANY(%s) AND (%s IS NULL OR b.code=%s)
                   AND (%s IS NULL OR b.code=ANY(%s)) AND (%s IS NULL OR s.section_key=ANY(%s))
                 ORDER BY r.remedy_id,b.book_id,m.sort_order,s.ordinal""",
                 (list(remedy_ids), book.upper() if book else None, book.upper() if book else None,
                  list(books) if books else None, list(books) if books else None,
                  list(sections) if sections else None, list(sections) if sections else None))
        cols = ("remedy_id","abbreviation","full_name","book_code","monograph_title","section_key","section_title","body_html","body_text","ordinal")
        return [dict(zip(cols, row)) for row in rows]

    def search_remedies(self, query: str, limit: int) -> list[dict]:
        term = f"%{query.strip()}%"
        rows = self._fetchall("""SELECT r.remedy_id,r.canonical_abbrev,r.full_name,r.common_name,r.kingdom,
                    COALESCE((SELECT jsonb_agg(jsonb_build_object('source_code',a.source_code,'alias',a.alias)
                      ORDER BY a.source_code,a.alias) FROM public.remedy_alias a WHERE a.remedy_id=r.remedy_id),'[]'::jsonb)
                 FROM public.remedy r WHERE r.canonical_abbrev ILIKE %s OR r.full_name ILIKE %s OR r.common_name ILIKE %s
                    OR EXISTS(SELECT 1 FROM public.remedy_alias a WHERE a.remedy_id=r.remedy_id AND a.alias ILIKE %s)
                 ORDER BY CASE WHEN r.canonical_abbrev ILIKE %s THEN 0 ELSE 1 END,r.canonical_abbrev LIMIT %s""",
                 (term,term,term,term,query.strip()+"%",int(limit)))
        cols = ("remedy_id","abbreviation","full_name","common_name","kingdom","aliases")
        return [dict(zip(cols,row)) for row in rows]

    def remedy_card(self, remedy_id: int) -> Optional[dict]:
        rows = self._fetchall("""SELECT r.remedy_id,r.canonical_abbrev,r.full_name,r.common_name,r.kingdom,
                    COALESCE((SELECT jsonb_agg(jsonb_build_object('source_code',a.source_code,'alias',a.alias)
                      ORDER BY a.source_code,a.alias) FROM public.remedy_alias a WHERE a.remedy_id=r.remedy_id),'[]'::jsonb),
                    COALESCE((SELECT jsonb_agg(jsonb_build_object('book_code',b.code,'title',m.title,'monograph_id',m.monograph_id)
                      ORDER BY b.book_id,m.sort_order) FROM public.mm_monograph m JOIN public.mm_book b USING(book_id)
                      WHERE m.remedy_id=r.remedy_id),'[]'::jsonb)
                 FROM public.remedy r WHERE r.remedy_id=%s""",(int(remedy_id),))
        if not rows: return None
        return dict(zip(("remedy_id","abbreviation","full_name","common_name","kingdom","aliases","materia_medica"),rows[0]))

    def remedy_rubrics(self, remedy_id: int, repertory: Optional[str], min_grade: int, limit: int) -> list[dict]:
        return [dict(zip(("rubric_id","repertory_code","chapter","name","path","grade"),row)) for row in self._fetchall(
            """SELECT rub.rubric_id,rep.code,rub.chapter,rub.name,rub.path,rr.grade
               FROM public.rubric_remedy rr JOIN public.rubric rub USING(rubric_id)
               JOIN public.repertory rep USING(repertory_id)
               WHERE rr.remedy_id=%s AND (%s IS NULL OR rep.code=%s) AND rr.grade >= %s
               ORDER BY rr.grade DESC,rep.code,rub.chapter,rub.sort_order LIMIT %s""",
            (int(remedy_id),repertory.upper() if repertory else None,repertory.upper() if repertory else None,int(min_grade),int(limit))) ]
