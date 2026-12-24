# AGENTS.md — Context for AI coding agents working on Symptom2Cure

Read this file completely before writing any code. It is the shared brief for every AI model
(Claude, GPT/Codex, Gemini, Cursor, Copilot, etc.) working on this repository.

## 1. What this project is

Symptom2Cure is a browser-based **homeopathic repertorization and reference tool** built as a
university semester project and now being expanded for a university MakerFest. Users (BHMS
students, interns, beginner homeopaths) pick symptoms ("rubrics") from classical repertories,
and the engine ranks remedies by how well they cover those symptoms. It is a **reference and
study tool, not a diagnostic or prescribing system**; that disclaimer must stay visible in the UI.

Product inspiration for the expansion: Similia (similia.io), especially its multi-repertory
search and its Materia Medica library (`/app/mm`).

**Hard deadline:** MakerFest, first week of December 2026. Feature freeze **Thu 26 Nov 2026**;
after that, bug fixes only. Domain decisions (remedy aliases, rubric mappings) are made by the
team's **BHMS doctor** — agents prepare review files, never decide these themselves.

## 2. Documents — read in this order

| Doc | Use it for |
|---|---|
| `AGENTS.md` (this file) | Current state, conventions, gotchas, how to work |
| `docs/expansion-plan-v2.md` | **The plan: phases, task IDs, acceptance criteria.** Pick tasks from here. |
| `docs/data-source-specification.md` | Exact HTML structure of every homeoint.org source and how to parse it |
| `docs/engineering-rules.md` | Engineering rules (layering, TypeScript, API versioning, validation) |
| `docs/architecture.md` | Original architecture baseline |
| `docs/product-requirements-v1.1.md` | Original product scope |
| `docs/design-system.md` | UX principles (see §6 below for which colour tokens win) |

If the plan and an older doc disagree, **the Expansion Plan v2 wins** for anything it covers.

## 3. Current state of the code (as of 24 Dec 2026)

```
backend/app/      FastAPI app, layered (P0.1 ✅):
  main.py          create_app(); mounts versioned repertory routes + frontend/dist
  api/v1/repertory_routes.py thin route handlers for PostgreSQL-backed repertory operations
  api/v1/materia_medica_routes.py P3.4 ✅ typed book/index/monograph/search/compare/remedy endpoints
  core/database.py process-local threaded connection pool warmed at API startup; app read
                   endpoints use autocommit
  services/        new_ranking (single-repertory ranking), rubric_search, state (settings only)
  repositories/    postgres_repertory.py — PostgreSQL repertory reads, search, and one-query ranking;
                   postgres_materia_medica.py — book, monograph, remedy, and FTS queries
  core/config.py   settings from env; paths resolved from the repo root
backend/tests/   repository and versioned API route tests; HTTP tests use a fake repository
db/migrations/   001–004 applied to Supabase, including rubric parent, path token, and trigram indexes.
                 Never edit an applied file; add NNN_next.sql instead.
db/apply.py      applies pending migrations (reads SUPABASE_DB_URL from env or .env)
server.py        3-line shim so `uvicorn server:app` still works — add nothing here
docs/            the plan and all specifications (table in §2)
data/legacy/     the team's first CSV extract, kept only for the parser regression test and benchmark
legacy/          retired Streamlit prototype (app.py, engine.py) — reference only, never import
frontend/        React 18 + Vite 6 + Tailwind 3; React Router and TS config added;
                 `src/lib/api/client.ts` calls the versioned new-schema API and coalesces duplicate
                 in-flight GET requests; existing screens remain JSX;
                 sticky study/reference disclaimer is visible in the header; `/about` provides
                 source credits and current/planned grading methodology; `/materia-medica` has the
                 dynamic book library, `/materia-medica/search` supports FTS filters/syntax, and
                 `/materia-medica/{book}/{title}` renders sections with a TOC.
  src/App.jsx, src/components/{Header, OmniSearchModal, SymptomBasket,
  RepertorizationResults, MateriaMedicaDrawer, DatabaseModal}.jsx
  src/components/ChapterNavigator.tsx + RubricTreeNode.tsx P2.6 ✅ → every rubric level of both books,
                 loaded on open; `src/lib/rubricPath.ts` adds the parent to deep rubric labels.
  src/features/pathway/ P8.0 ✅ → `/` asks "I practise" or "I'm learning"; `/clinic` and `/learn` open
                 only on their own side; the repertory workspace is at `/repertory`. Each side has its
                 own browser storage key, so practice and clinic cases never mix.
  src/features/clinic/ P7.0 ✅ → record types, storage, 10 made-up patients, "Reset demo". A patient is
                 a saved case; clinic records point to it by `caseId`. Dates are Indian days, money is paise.
  src/features/cases/CaseWorkspaceContext.tsx keeps the active case above route changes; `/cases`
  stores coded demo cases, optional age/language/occupation, first/follow-up clinic visit notes,
  selected rubrics and analysis history in browser localStorage. Small clinics can use the
  browser-generated `P-0001` style code or enter their existing clinic/OPD code; uniqueness is
  checked among cases in this browser. This remains demo-only, with no sign-in or DB storage.
data/curated/    kent_scope.yaml, boericke_scope.yaml, concordance_scope.yaml (approved 29 Oct)
pipeline/fetch/homeoint.py   P0.5 downloader (stdlib only) → data/raw/homeoint/ + _manifest.csv
pipeline/parsers/kent_repertory.py  P1.2+P1.3 ✅ → data/processed/kent/{remedies,rubrics,rubric_remedies}.csv,
                 report.md, unresolved_remedies.csv (doctor review). 65,635 rubrics, 447,024 links.
                 Hierarchy: depth 0 = chapter root (carries chapter-wide remedies), 1 = main rubric.
pipeline/load/kent_to_db.py P1.4 ✅ → doctor-approved Kent aliases; 41,338 scoped rubrics,
                 283,990 rubric–remedy links loaded transactionally; report at
                 data/processed/reports/kent.md.
pipeline/load/boericke_repertory_to_db.py P2.4 ✅ → 4,028 scoped rubrics and 31,011 canonical
                 links loaded transactionally; report includes excluded reviewed aliases.
backend/app/repositories/postgres_repertory.py P1.5 ✅ → SQL ranking and
                 backend/scripts/benchmark_new_ranking.py compares a 20-rubric legacy sample.
backend/app/services/rubric_search.py P1.6 ✅ → indexed token/trigram search; typo benchmark passes.
P1.7 ✅ → frontend and backend use the new PostgreSQL schema only; legacy CSV runtime and
                 fabricated Materia Medica fallback removed. Production frontend build passes.
pipeline/parsers/boericke_repertory.py P2.3 ✅ → data/processed/boericke_rep/{rubrics,
                 rubric_remedies}.csv + report.md; all 31 pages, continuation files joined.
pipeline/normalize/boericke_aliases.py P2.2 ✅ → workbook decisions authorized by the user applied;
                 explicit Defer/Reject rows are recorded in data/curated/boericke_alias_exclusions.csv.
pipeline/parsers/boericke_mm.py P3.1 ✅ → 688 monographs, sanitized section HTML and folded search text;
                 6,386 sections; duplicate AMBR and COCC abbreviation anchors reported.
pipeline/load/boericke_mm_to_db.py P3.3 ✅ → 688 monographs, 6,386 sections, all 688 linked;
                 FTS verified after workbook decisions were authorized for project use.
P3.4 ✅ → typed MM and remedy API routes; live end-to-end search p95 227.1 ms with pooled DB connections.
P3.5 ✅ → library/index and monograph reader verified at 375 px; all 688 Boericke entries are browsable.
P3.6 ✅ → FTS search UI with filters, phrase/exclusion syntax, grouped results, highlighting, empty state.
P3.7 ✅ → monograph comparison by remedy or book, aligned sections and visible gaps; production build passes.
P3.8 ✅ → repertory drawer and MM reader link through DB APIs; add-to-case adds actual Kent rubrics,
                 not remedy records as symptoms. Production frontend build passes.
pipeline/normalize/mm_section_map.py P3.2 ✅ → doctor-approved 79-row map in
                 data/curated/mm_section_map.csv; draft remains in data/processed/.
pipeline/normalize/remedy_names.py  alias_norm() — the ONE place abbreviations are normalized
pipeline/tests/              pytest, no network
```

**Database:** Supabase project `symptom2cure` (ref `wqsxcskzuptxvltpbbmw`, Mumbai, in "HetSagar's
Org", free plan — pauses after 7 days idle; unpause in the dashboard). Migrations 001–004 are
applied. It holds the new schema, in-scope Kent data (41,338 rubrics, 283,990 links), Boericke
Repertory data (4,028 rubrics, 31,011 canonical links), and Boericke Materia Medica (688 monographs,
6,386 sections, all 688 linked). The user authorized the completed Claude decision workbook for this
project; 174 source repertory links across 97 explicit Defer/Reject aliases were excluded. There are
1,077 canonical remedies and 2,498 source aliases. The full-text acceptance query for
“burning stomach” finds Ars. in Stomach. Backend reads `SUPABASE_DB_URL` from the environment or
repo `.env`; there is no CSV runtime. RLS is enabled with no policies on purpose: the backend
connects as the DB owner; Supabase's public REST API stays closed.

Current project gaps: explicit workbook Defer/Reject choices remain excluded from Boericke Repertory
links; see `data/curated/boericke_alias_exclusions.csv`. The dashboard now has a Kent/Boericke source
switch for browsing, search, and single-source ranking. Switching sources clears the basket to avoid
mixing rubrics before doctor-reviewed concordance exists. The Boericke view is explicitly labeled as
not cross-mapped; hybrid grading remains future Phase 4 work. The live `rubric_link` table currently
has no reviewed links. Case records are local to the browser and have no sign-in or access control;
use fictional or anonymized data only. No patient records are sent to PostgreSQL.

## 4. Target architecture (summary)

```
homeoint.org HTML ──► pipeline/ (fetch → parse → normalize → validate → load) ──► PostgreSQL (Supabase)
                                                                                   ▲
React + TS frontend ──► FastAPI /api/v1 ──► services ──► repositories ─────────────┘
```

Target repo layout (create folders as tasks need them; do not pre-create empty ones):

```
backend/app/{main.py, api/v1/, schemas/, services/, repositories/, core/config.py}
backend/tests/
pipeline/{fetch/, parsers/, normalize/, concordance/, load/, validate/, config/}
pipeline/tests/fixtures/          # saved HTML snapshots used by parser tests
db/migrations/NNN_name.sql        # plain SQL, applied in order
data/raw/                         # downloaded HTML cache — GITIGNORED
data/processed/                   # generated CSV/JSONL — reproducible, may be gitignored
data/legacy/                      # original CSV extract — test baseline only, never edit
data/curated/                     # HUMAN-REVIEWED files — COMMITTED, never auto-overwritten
frontend/src/features/{repertory, analysis, materia-medica, concordance-review}/
frontend/src/lib/api/             # typed API client; components never call fetch() directly
```

## 5. Data conventions (non-negotiable)

1. **Grades use natural order: higher = stronger, `1..grade_max` per repertory.**
   - Kent: `grade_max = 3` (3 = bold/red, 2 = italic/blue, 1 = plain).
   - Boericke Repertory: `grade_max = 2` (2 = italic, 1 = plain).
   - Converting the legacy CSV: `new_grade = 4 - old_grade`.
   - Normalized weight used in cross-repertory scoring: `grade / grade_max`.
2. **Stable keys survive re-ingestion.** Database integer IDs may change on every rebuild, so
   curated data never references them. Use:
   - `rubric_key` = `<REPERTORY_CODE>|<normalized full path>`, e.g. `KENT|HEARING>ACUTE>music, to`
     (normalize: NFC Unicode, collapse whitespace, trim; keep original case and punctuation).
   - `remedy.canonical_abbrev` (Kent-style abbreviation, e.g. `Nux-v.`) as the remedy key.
3. **Curated files are the source of truth for human judgement** and live in `data/curated/`:
   `remedy_aliases.csv`, `rubric_links.csv` (verified cross-repertory mappings),
   `mm_section_map.csv`, `kent_scope.yaml`, `boericke_scope.yaml`, `concordance_scope.yaml`. Pipeline scripts may *read* them and may write
   *candidate* files to `data/processed/`, but must never overwrite a curated file.
4. **Only `status = verified` rubric links are used in scoring.** Candidates are shown in the
   review UI only.
5. Source text is public-domain (pre-1929), but the HTML digitizations are © Médi-T and hosted on
   homeoint.org. Every repertory and book row stores an `attribution` string, and the UI shows it.
   Do not publish raw scraped dumps; the repo commits code + curated files, not `data/raw/`.
6. Text encoding: homeoint.org pages are **windows-1252**. Decode explicitly. Keep ligatures and
   diacritics (Æ, œ, ä) in display text; strip/fold them only in search/normalization keys.

## 6. Coding conventions

- Backend: Python 3.10+, FastAPI, Pydantic v2, psycopg (v3) or psycopg2, plain SQL in
  repository modules. Routes thin → services → repositories (Rules doc §6). New routes under
  `/api/v1/`. Keep old unversioned routes working until the frontend has switched, then delete.
- Frontend: **new files in TypeScript (`.tsx`/`.ts`)**. Existing `.jsx` files may stay until
  touched; when you substantially edit one, convert it. Add `react-router-dom` for pages.
- Styling: the implemented Tailwind tokens in `frontend/tailwind.config.js` (`paper`, `ink`,
  `sage`, `terracotta`, `cobalt`; Newsreader / Plus Jakarta Sans / JetBrains Mono) are the
  **source of truth** for the existing UI. Do not introduce new colours or fonts; the navy/teal
  palette in the Design System doc is superseded unless the team says otherwise.
- Grade badge colours everywhere: top grade → terracotta, middle → cobalt, plain → ink-muted.
- Pipeline: Python, stdlib `html.parser` or BeautifulSoup + `lxml`. Every parser has pytest
  tests against saved fixture HTML in `pipeline/tests/fixtures/`. No network in tests.
- Fetching: one polite downloader (`pipeline/fetch/`) with on-disk cache in `data/raw/`,
  ≥1 s between requests, custom User-Agent naming the project. Parsers read only from the cache.
- No secrets in code. DB URL comes from `SUPABASE_DB_URL` (see `.env.example`).
- Keep the demo working offline: the MakerFest laptop runs a local PostgreSQL loaded from the
  same pipeline output. Do not add new features to the legacy CSV/pandas fallback path.

## 7. How to work on a task

1. Pick an unclaimed task ID from the Expansion Plan (e.g. `P1.3`). Check its dependencies are done.
2. Mark it in the plan's task table: `🔄 <agent/model name> <date>`. One task per agent at a time.
3. Work on a branch named `feat/<task-id>-short-name` (e.g. `feat/P1.3-kent-parser`).
4. Meet **every** acceptance criterion listed for the task; add tests; run them.
5. Update the task row to `✅` with a one-line note, and update §3 of this file if you changed
   the "current state" (new folders, removed legacy code, new commands).
6. If you discover something the next agent must know (a source quirk, a decision), add it to
   the **Decisions & Discoveries log** at the bottom of the Expansion Plan. Do not bury it in a
   commit message.
7. If a task needs a domain decision (homeopathy judgement, e.g. "is this rubric equivalent?"),
   do not guess: write a candidate file and flag it for the human reviewer.

## 8. Commands

```bash
# backend (from the repo root; API docs at http://localhost:8000/docs)
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt   # once
uvicorn backend.app.main:app --reload --port 8000      # or the old: uvicorn server:app
# database migrations (needs .env with SUPABASE_DB_URL — copy .env.example)
python db/apply.py --status && python db/apply.py
# frontend
cd frontend && npm install && npm run dev
# if port 8000 is taken: run the backend on 8010, then S2C_API_TARGET=http://127.0.0.1:8010 npm run dev
# (run the backend and the frontend in two terminals)
# download all source pages into data/raw/homeoint/ (once per machine, ~20–25 min, resumable)
python3 pipeline/fetch/homeoint.py
# parse Kent from the cache (≈7 s) → data/processed/kent/ (git-ignored)
python3 -m pipeline.parsers.kent_repertory
# parse Boericke Repertory (31 cached section pages) → data/processed/boericke_rep/
python3 -m pipeline.parsers.boericke_repertory
# prepare Boericke alias matches and BHMS review candidates → data/processed/
python3 -m pipeline.normalize.boericke_aliases
# parse all Boericke MM monographs → data/processed/boericke_mm/
python3 -m pipeline.parsers.boericke_mm
# draft the MM printed-heading map for reviewer confirmation
python3 -m pipeline.normalize.mm_section_map
# validate Kent scope/data without a database connection
python3 -m pipeline.load.kent_to_db --validate-only
# validate Boericke Repertory (fails without writing when alias/remedy decisions are pending)
python3 -m pipeline.load.boericke_repertory_to_db --validate-only
# validate Boericke MM, then dry-run and load it into PostgreSQL
python3 -m pipeline.load.boericke_mm_to_db --validate-only
python3 -m pipeline.load.boericke_mm_to_db --dry-run
python3 -m pipeline.load.boericke_mm_to_db
# when the reviewed subset is safe but below 98% link coverage, keep disputed aliases unlinked
python3 -m pipeline.load.boericke_mm_to_db --dry-run --allow-below-link-threshold
# tests
python3 -m pytest                          # runs pipeline/tests + backend/tests (pytest.ini)
# GitHub runs the tests and the frontend build on every PR: .github/workflows/checks.yml
```
Update this section when commands change (e.g. when `server.py` moves to `backend/app/main.py`).

## 9. Glossary (for agents without homeopathy background)

- **Repertory**: an index of symptoms. Each entry (**rubric**) lists remedies, each with a
  **grade** (typographic emphasis = strength of evidence). Rubrics are hierarchical:
  `EAR > PAIN > night`.
- **Repertorization**: choosing several rubrics for a patient and ranking the remedies that
  cover the most rubrics with the highest grades.
- **Materia Medica (MM)**: a book describing each remedy, usually organised by body section
  (Mind, Head, Eyes, … Modalities, Relationship, Dose). A remedy's entry is a **monograph**.
- **Modalities**: what makes symptoms worse ("agg.", "<") or better ("amel.", ">").
- **Abbreviation**: remedies are cited by short forms (`Acon.`, `Nux-v.`, `Calc. c.`); the same
  remedy is abbreviated differently in different books — hence `remedy_aliases.csv`.
- **Kent**: J.T. Kent's Repertory (symptom-oriented, 3 grades). **Boericke Repertory**: O.E.
  Boericke's clinical repertory, 1927 (disease-oriented headings, 2 grades). **Boericke MM**:
  W. Boericke's Pocket Manual of Materia Medica, 9th ed. 1927.
