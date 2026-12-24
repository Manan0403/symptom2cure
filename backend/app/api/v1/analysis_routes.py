"""Combined analysis across repertories (plan §4 and §6)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ...repositories.postgres_analysis import PostgresAnalysisRepository
from ...schemas.analysis import AnalysisRequest
from ...services.combined_analysis import RubricNotAvailable, UnknownRepertory, analyse
from .repertory_routes import get_repository

router = APIRouter(tags=["analysis"])


def get_analysis_repository(repository=Depends(get_repository)) -> PostgresAnalysisRepository:
    return PostgresAnalysisRepository(repository.connection)


@router.post("/analysis")
def run_analysis(request: AnalysisRequest,
                 repository: PostgresAnalysisRepository = Depends(get_analysis_repository)):
    try:
        return analyse(repository, request)
    except UnknownRepertory as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RubricNotAvailable as exc:
        raise HTTPException(status_code=422, detail=str(exc))
