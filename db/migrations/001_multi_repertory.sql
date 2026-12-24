-- 001_multi_repertory.sql — Plan v2 §3 (task P0.2)
-- New multi-repertory + Materia Medica schema. Does NOT touch the legacy tables
-- (public.rubrics / public.remedies / public.rubric_remedies), which keep serving the current app.
-- Works on Supabase and on plain PostgreSQL 14+. Apply with: python db/apply.py

-- ---------- migration bookkeeping (used by db/apply.py) ----------
CREATE TABLE IF NOT EXISTS public.schema_migrations (
  version     text PRIMARY KEY,
  applied_at  timestamptz NOT NULL DEFAULT now()
);

-- ---------- extensions ----------
-- Supabase convention: extensions live in their own schema.
CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions;

-- ---------- Repertories ----------
CREATE TABLE public.repertory (
  repertory_id  smallint PRIMARY KEY,
  code          text UNIQUE NOT NULL,                 -- 'KENT', 'BOERICKE_REP'
  title         text NOT NULL,
  author        text NOT NULL,
  year          smallint,
  grade_max     smallint NOT NULL CHECK (grade_max BETWEEN 1 AND 5),
  grade_labels  jsonb NOT NULL,                       -- {"3":"Bold","2":"Italic","1":"Plain"}
  source_url    text,
  attribution   text NOT NULL
);
COMMENT ON TABLE public.repertory IS 'One row per repertory book. Grades in rubric_remedy are 1..grade_max, higher = stronger.';

-- ---------- Remedies (one canonical row per remedy, shared by all books) ----------
CREATE TABLE public.remedy (
  remedy_id        serial PRIMARY KEY,
  canonical_abbrev text UNIQUE NOT NULL,              -- Kent style: 'Nux-v.'
  full_name        text NOT NULL,                     -- 'Nux Vomica'
  common_name      text,                              -- 'Poison Nut'
  kingdom          text CHECK (kingdom IN ('plant','mineral','animal','nosode','other'))
);

CREATE TABLE public.remedy_alias (
  remedy_id   int  NOT NULL REFERENCES public.remedy ON DELETE CASCADE,
  source_code text NOT NULL,                          -- repertory.code, mm_book.code, or 'ANY'
  alias       text NOT NULL,                          -- as printed: 'Nux v.'
  alias_norm  text NOT NULL,                          -- normalized key: 'nux-v'
  PRIMARY KEY (source_code, alias_norm)
);
CREATE INDEX remedy_alias_remedy_idx ON public.remedy_alias (remedy_id);

-- ---------- Rubrics ----------
CREATE TABLE public.rubric (
  rubric_id     serial PRIMARY KEY,
  repertory_id  smallint NOT NULL REFERENCES public.repertory,
  rubric_key    text UNIQUE NOT NULL,                 -- 'KENT|EAR>PAIN>night' — stable across rebuilds
  parent_id     int REFERENCES public.rubric ON DELETE CASCADE,
  chapter       text NOT NULL,                        -- 'EAR' (Boericke: section file stem, e.g. 'respiratory')
  name          text NOT NULL,                        -- full printed text of this level
  main_key      text NOT NULL,                        -- uppercase main-rubric key of the branch, e.g. 'PAIN'
  path          text NOT NULL,                        -- 'EAR > PAIN > night'
  depth         smallint NOT NULL,
  sort_order    int NOT NULL,                         -- order in the book
  see_also      text,
  source_page   text,                                 -- Kent 'p. 321'
  source_anchor text,                                 -- Boericke '#auricleeczema'
  remedy_count  int NOT NULL DEFAULT 0
);
CREATE INDEX rubric_parent_idx  ON public.rubric (repertory_id, parent_id);
CREATE INDEX rubric_chapter_idx ON public.rubric (repertory_id, chapter, main_key);
CREATE INDEX rubric_path_trgm   ON public.rubric USING gin (path extensions.gin_trgm_ops);

CREATE TABLE public.rubric_remedy (
  rubric_id int      NOT NULL REFERENCES public.rubric ON DELETE CASCADE,
  remedy_id int      NOT NULL REFERENCES public.remedy,
  grade     smallint NOT NULL CHECK (grade >= 1),     -- NATURAL order: higher = stronger
  PRIMARY KEY (rubric_id, remedy_id)
);
CREATE INDEX rubric_remedy_remedy_idx ON public.rubric_remedy (remedy_id);

-- ---------- Cross-repertory concordance ----------
CREATE TABLE public.rubric_link (
  link_id     serial PRIMARY KEY,
  rubric_a    int  NOT NULL REFERENCES public.rubric ON DELETE CASCADE,  -- convention: Kent side
  rubric_b    int  NOT NULL REFERENCES public.rubric ON DELETE CASCADE,  -- other repertory
  relation    text NOT NULL CHECK (relation IN ('equivalent','a_broader','a_narrower','related')),
  status      text NOT NULL CHECK (status IN ('candidate','verified','rejected')),
  confidence  real,
  method      text NOT NULL,                          -- 'auto-v1' | 'manual'
  reviewed_by text,
  reviewed_at timestamptz,
  note        text,
  UNIQUE (rubric_a, rubric_b),
  CHECK (rubric_a <> rubric_b)
);
CREATE INDEX rubric_link_b_idx      ON public.rubric_link (rubric_b);
CREATE INDEX rubric_link_status_idx ON public.rubric_link (status);

-- ---------- Materia Medica ----------
CREATE TABLE public.mm_book (
  book_id      smallint PRIMARY KEY,
  code         text UNIQUE NOT NULL,                  -- 'BOERICKE_MM', 'KENT_LECT', 'ALLEN_KEY'
  title        text NOT NULL,
  author       text NOT NULL,
  year         smallint,
  edition      text,
  source_url   text,
  attribution  text NOT NULL,
  has_sections boolean NOT NULL DEFAULT true
);

CREATE TABLE public.mm_monograph (
  monograph_id serial PRIMARY KEY,
  book_id      smallint NOT NULL REFERENCES public.mm_book,
  remedy_id    int REFERENCES public.remedy,          -- NULL only if unresolved (must be reported)
  title        text NOT NULL,                         -- 'ACONITUM NAPELLUS'
  common_name  text,                                  -- 'Monkshood'
  source_url   text,
  sort_order   int NOT NULL,
  UNIQUE (book_id, title)
);
CREATE INDEX mm_monograph_remedy_idx ON public.mm_monograph (remedy_id);

CREATE TABLE public.mm_section (
  section_id    serial PRIMARY KEY,
  monograph_id  int NOT NULL REFERENCES public.mm_monograph ON DELETE CASCADE,
  section_key   text NOT NULL,                        -- canonical: mind, head, …, modalities, relationship, dose, general, lecture, keynotes, other
  section_title text NOT NULL,                        -- as printed, e.g. 'Mind'
  ordinal       smallint NOT NULL,
  body_html     text NOT NULL,                        -- sanitized: <p>, <em>, <strong>, <br> only
  body_text     text NOT NULL,                        -- plain text for snippets
  search_text   text NOT NULL,                        -- body_text with diacritics folded by the pipeline
  tsv           tsvector GENERATED ALWAYS AS (to_tsvector('english'::regconfig, search_text)) STORED
);
CREATE INDEX mm_section_tsv_idx       ON public.mm_section USING gin (tsv);
CREATE INDEX mm_section_monograph_idx ON public.mm_section (monograph_id, ordinal);
CREATE INDEX mm_section_key_idx       ON public.mm_section (section_key);

-- ---------- Reference rows (fixed codes; IDs are part of the contract) ----------
INSERT INTO public.repertory (repertory_id, code, title, author, year, grade_max, grade_labels, source_url, attribution) VALUES
 (1, 'KENT', 'Repertory of the Homoeopathic Materia Medica', 'James Tyler Kent', 1897, 3,
  '{"3":"Bold","2":"Italic","1":"Plain"}', 'http://www.homeoint.org/books/kentrep/index.htm',
  'Text public domain. HTML edition © 1998 Médi-T, via homeoint.org.'),
 (2, 'BOERICKE_REP', 'Repertory', 'Oscar E. Boericke', 1927, 2,
  '{"2":"Italic","1":"Plain"}', 'http://www.homeoint.org/books4/boerirep/index.htm',
  'Text public domain. HTML edition © 2000 Médi-T, via homeoint.org.');

INSERT INTO public.mm_book (book_id, code, title, author, year, edition, source_url, attribution, has_sections) VALUES
 (1, 'BOERICKE_MM', 'Pocket Manual of Homœopathic Materia Medica', 'William Boericke', 1927, '9th',
  'http://www.homeoint.org/books/boericmm/index.htm',
  'Text public domain. HTML edition © 1999 Médi-T, via homeoint.org.', true),
 (2, 'KENT_LECT', 'Lectures on Homœopathic Materia Medica', 'James Tyler Kent', 1905, NULL,
  'http://www.homeoint.org/books3/kentmm/index.htm',
  'Text public domain. Online edition presented by Dr Robert Séror, via homeoint.org.', false),
 (3, 'ALLEN_KEY', 'Keynotes and Characteristics with Comparisons', 'Henry Clay Allen', 1898, NULL,
  'http://www.homeoint.org/books/allkeyn/index.htm',
  'Text public domain. HTML edition © Médi-T, via homeoint.org.', false);

-- ---------- Security ----------
-- The backend connects as the database owner (bypasses RLS). Enabling RLS with no policies keeps
-- these tables closed to Supabase's public REST API (anon / authenticated keys).
ALTER TABLE public.schema_migrations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.repertory      ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.remedy         ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.remedy_alias   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rubric         ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rubric_remedy  ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rubric_link    ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mm_book        ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mm_monograph   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mm_section     ENABLE ROW LEVEL SECURITY;

INSERT INTO public.schema_migrations (version) VALUES ('001_multi_repertory');
