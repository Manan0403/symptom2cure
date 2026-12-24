"""Routes for the new repertory schema. Keep database access behind repository methods."""

from __future__ import annotations

from typing import Iterator

from fastapi import APIRouter, Depends, HTTPException, Query

from ...core.database import get_db_connection
from ...repositories.postgres_repertory import PostgresRepertoryRepository
from ...schemas.repertory import RepertorizeRequest
from ...services.new_ranking import repertorize_single
from ...services.rubric_search import search_rubrics as search_use_case
from ...services.state import AppState

router = APIRouter(prefix="/repertories", tags=["repertories"])


def get_repository(connection=Depends(get_db_connection)) -> Iterator[PostgresRepertoryRepository]:
    yield PostgresRepertoryRepository(connection)


@router.get("/{repertory_code}/status")
def get_status(repertory_code: str,
               repository: PostgresRepertoryRepository = Depends(get_repository)):
    status = repository.repertory_status(repertory_code)
    if status is None:
        raise HTTPException(status_code=404, detail="Repertory not found.")
    return status


@router.get("/{repertory_code}/chapters")
def get_chapters(repertory_code: str,
                 repository: PostgresRepertoryRepository = Depends(get_repository)):
    if repository.repertory(repertory_code) is None:
        raise HTTPException(status_code=404, detail="Repertory not found.")
    return repository.chapters(repertory_code)


@router.get("/{repertory_code}/rubrics/search")
def search(repertory_code: str, q: str = Query(..., min_length=1), limit: int = Query(40, ge=1, le=100),
           repository: PostgresRepertoryRepository = Depends(get_repository)):
    if repository.repertory(repertory_code) is None:
        raise HTTPException(status_code=404, detail="Repertory not found.")
    return search_use_case(repository, q, repertory_code, limit)


@router.get("/{repertory_code}/rubrics/{parent_id}/children")
def get_children(repertory_code: str, parent_id: int,
                 repository: PostgresRepertoryRepository = Depends(get_repository)):
    parent = repository.rubric(repertory_code, parent_id)
    if parent is None:
        raise HTTPException(status_code=404, detail="Parent rubric not found.")
    return repository.children(repertory_code, parent_id)


@router.get("/{repertory_code}/rubrics/{rubric_id}")
def get_rubric(repertory_code: str, rubric_id: int,
               repository: PostgresRepertoryRepository = Depends(get_repository)):
    rubric = repository.rubric(repertory_code, rubric_id)
    if rubric is None:
        raise HTTPException(status_code=404, detail="Rubric not found.")
    return rubric


@router.post("/{repertory_code}/repertorize")
def repertorize(repertory_code: str, request: RepertorizeRequest,
                repository: PostgresRepertoryRepository = Depends(get_repository)):
    repertory = repository.repertory(repertory_code)
    if repertory is None:
        raise HTTPException(status_code=404, detail="Repertory not found.")
    return repertorize_single(repository, request.rubric_ids,
                              request.weights, repertory["repertory_id"])


@router.get("/{repertory_code}/remedies/{remedy_id}")
def get_remedy(repertory_code: str, remedy_id: int,
               repository: PostgresRepertoryRepository = Depends(get_repository)):
    if repository.repertory(repertory_code) is None:
        raise HTTPException(status_code=404, detail="Repertory not found.")
    remedy = repository.remedy(remedy_id)
    if remedy is None:
        raise HTTPException(status_code=404, detail="Remedy not found.")
    return remedy
