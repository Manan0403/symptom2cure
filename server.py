"""Compatibility entry point — the backend now lives in backend/app/ (Plan task P0.1).

`uvicorn server:app --port 8000` keeps working. New code goes in backend/app/, not here.
"""

from backend.app.main import app  # noqa: F401

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)
