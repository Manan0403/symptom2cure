-- P1.6: fuzzy single-word lookup targets the printed rubric text, not ancestor words in its path.
CREATE INDEX IF NOT EXISTS rubric_name_trgm
  ON public.rubric USING gin (lower(name) extensions.gin_trgm_ops);

INSERT INTO public.schema_migrations (version)
VALUES ('004_rubric_name_trgm')
ON CONFLICT (version) DO NOTHING;
