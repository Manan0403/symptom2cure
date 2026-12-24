-- 002_rubric_parent_index.sql
-- Supabase performance advisor: foreign key rubric.parent_id had no covering index
-- (rubric_parent_idx leads with repertory_id). Needed for fast child lookups and
-- for ON DELETE CASCADE on parent rubrics.
CREATE INDEX IF NOT EXISTS rubric_parent_id_idx ON public.rubric (parent_id);

INSERT INTO public.schema_migrations (version) VALUES ('002_rubric_parent_index');
