"""FastAPI application factory.

Run from the repository root with either:
    uvicorn backend.app.main:app --reload --port 8000
    uvicorn server:app --reload --port 8000        # old command, still works
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.v1.analysis_routes import router as analysis_router
from .api.v1.repertory_routes import router as repertory_router
from .api.v1.materia_medica_routes import router as materia_medica_router
from .core.database import close_database_pools, warm_database_pool
from .core.config import load_settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def create_app() -> FastAPI:
    settings = load_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            # Pay the initial Supabase connection cost while the API starts rather than
            # making the first dashboard request wait for DNS/TLS/pool setup.
            warm_database_pool(settings.db_url)
            yield
        finally:
            close_database_pools()

    app = FastAPI(
        title="Symptom2Cure Repertory API",
        description="Study and reference API for repertory data and grading.",
        version="2.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(  # local Vite dev server
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    @app.exception_handler(RequestValidationError)
    async def refuse_request(_request: Request, exc: RequestValidationError):
        # The default reply repeats the bad value, and fails with a 500 when that value is NaN or infinite.
        return JSONResponse(status_code=422, content={"detail": [
            {"type": error["type"], "loc": error["loc"], "msg": error["msg"]} for error in exc.errors()]})

    app.include_router(repertory_router, prefix="/api/v1")
    app.include_router(materia_medica_router, prefix="/api/v1")
    app.include_router(analysis_router, prefix="/api/v1")

    # Serve the production frontend build, if present. Must be mounted last.
    if settings.frontend_dist.exists():
        app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="static")
    return app


app = create_app()
