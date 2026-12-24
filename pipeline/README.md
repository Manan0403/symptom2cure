# pipeline/

Offline data pipeline: `fetch → parse → normalize → validate → load` (see
`docs/expansion-plan-v2.md` §3 and `AGENTS.md`).

| Folder | Status | Purpose |
|---|---|---|
| `fetch/` | ✅ P0.5 | Download homeoint.org pages into `data/raw/homeoint/` (git-ignored) |
| `parsers/` | ✅ P1.3, P2.3, P3.1 | Turn cached Kent, Boericke Repertory, and Boericke MM HTML into rows |
| `normalize/` | 🔄 P2.2, P3.2 | Match remedy aliases and draft the MM section map for human review |
| `load/` | ✅ P1.4, P2.4 | Validate and load the books into the database |
| `concordance/` | 🔄 P4.2, P4.4 | Suggest Kent–Boericke links, collect the doctor's answers, import them |
| `tests/` | ✅ | pytest, **no network**; fixtures in `tests/fixtures/` |

## Download the sources (run once, ~20–25 min)

From the repository root, on a machine that can reach http://www.homeoint.org:

```bash
python3 pipeline/fetch/homeoint.py
```

- Needs only Python 3.9+ (standard library; nothing to install).
- Polite: one request per second, identifies itself with a User-Agent.
- Safe to interrupt and re-run: cached pages are skipped; only missing pages are fetched.
- Trial run: `python3 pipeline/fetch/homeoint.py --max-pages 10`
- One book only: `python3 pipeline/fetch/homeoint.py --only BOERICKE_MM`
- Ends with a per-book summary and writes `data/raw/homeoint/_manifest.csv`
  (source, url, path, status, bytes, sha256, fetched_at). Exit code 0 = complete.

Expected minimums (checked automatically): Kent ≥ 285 content pages, Boericke Repertory ≥ 31
section pages, Boericke MM ≥ 688 monographs, Kent's Lectures ≥ 180 pages, Allen's Keynotes ≥ 12 files.

`data/raw/` is never committed (the HTML digitizations are © Médi-T / Dr R. Séror). Every
teammate who needs the cache runs the command once on their own machine.

## Parse cached repertories and prepare alias review

From the repository root:

```bash
python3 -m pipeline.parsers.kent_repertory
python3 -m pipeline.parsers.boericke_repertory
python3 -m pipeline.normalize.boericke_aliases
python3 -m pipeline.parsers.boericke_mm
python3 -m pipeline.normalize.mm_section_map
```

The Boericke parser writes reproducible files to `data/processed/boericke_rep/`. The alias
resolver reads those files, Kent's remedy list, and Boericke's abbreviation index, then writes
`data/processed/boericke_alias_resolutions.csv`, `alias_review.csv`, and
`boericke_new_remedies_review.csv`, and one combined doctor sheet at
`data/processed/boericke_alias_review_for_doctor.csv`. Review candidates are not copied into
`data/curated/`; the BHMS reviewer records approved mappings in `data/curated/remedy_aliases.csv`.
Rows explicitly marked for secondary verification are held in
`data/processed/boericke_secondary_verification.csv` and are not curated mappings.
`rapidfuzz` is used for suggestions when installed; an offline standard-library fallback is available.
The MM parser writes monographs and sanitized sections to `data/processed/boericke_mm/`. The
section-map command drafts `data/processed/mm_section_map_review.csv`; the doctor-approved map is
in `data/curated/mm_section_map.csv`.

## Tests

```bash
pip install pytest      # once
python3 -m pytest pipeline/tests
```

## Link Kent and Boericke entries

```bash
python3 -m pipeline.concordance.generate_candidates --depth 0   # main headings only
```

This writes `data/processed/concordance/review.html`, a single page that works offline. The doctor answers
in the browser and saves `rubric_links.csv`. Check that file, then import it:

```bash
python3 -m pipeline.concordance.import_links rubric_links.csv            # check only, changes nothing
python3 -m pipeline.concordance.import_links rubric_links.csv --commit   # after a backup and approval
```
