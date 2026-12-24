# legacy/ — retired code (Plan task P0.6)

Kept for reference only. Nothing here is run, installed, imported or tested.

| File | What it was | Replaced by |
|---|---|---|
| `app.py` | Streamlit prototype UI (chapter browser, symptom basket, grade sliders, results grid) | React app in `frontend/` |
| `engine.py` | `HomeopathicEngine`: CSV / Postgres loading and ranking, used by `app.py` | `backend/app/` (repositories/legacy_kent.py, services/ranking.py, services/rubric_catalog.py) |

Retired on 29 Oct 2026. Streamlit and matplotlib were removed from `requirements.txt` at the
same time. To try the old prototype anyway:

```bash
pip install streamlit matplotlib
cd legacy && streamlit run app.py      # expects the CSVs one level up; may need path edits
```

Do not add new code here. If something in these files is still useful, port it into
`backend/app/` or `frontend/` with tests.
