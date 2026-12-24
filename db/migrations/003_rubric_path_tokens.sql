-- P1.6: GIN index for all-token rubric path searches (e.g. "head pain").
-- The trigram GIN index from 001 continues to serve prefix/contains/fuzzy lookups.
CREATE INDEX IF NOT EXISTS rubric_path_tokens_idx
  ON public.rubric USING gin (to_tsvector('simple', path));

INSERT INTO public.schema_migrations (version)
VALUES ('003_rubric_path_tokens')
ON CONFLICT (version) DO NOTHING;
