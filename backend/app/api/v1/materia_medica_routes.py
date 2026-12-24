"""Versioned read endpoints for Materia Medica and the shared remedy index."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from ...repositories.postgres_materia_medica import PostgresMateriaMedicaRepository
from ...schemas.materia_medica import (MMBook, MMCompareRow, MMIndexEntry, MMMonograph,
                                       MMSearchHit, RemedyCard, RemedyRubric)
from .repertory_routes import get_repository

router = APIRouter(tags=["materia-medica", "remedies"])


def get_mm_repository(repository=Depends(get_repository)):
    return PostgresMateriaMedicaRepository(repository.connection)


def _csv_values(value: Optional[str], *, upper: bool = False) -> Optional[list[str]]:
    values = [part.strip() for part in value.split(",") if part.strip()] if value else None
    return [v.upper() for v in values] if values and upper else values


@router.get("/mm/books", response_model=list[MMBook])
def list_books(repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    return repository.books()


@router.get("/mm/books/{code}/index", response_model=list[MMIndexEntry])
def book_index(code: str, letter: Optional[str] = Query(None, min_length=1, max_length=1),
               repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    if not repository.has_book(code):
        raise HTTPException(status_code=404, detail="Materia Medica book not found.")
    return repository.book_index(code, letter.upper() if letter else None)


@router.get("/mm/remedies/{remedy_id}", response_model=list[MMMonograph])
def monographs_for_remedy(remedy_id: int, books: Optional[str] = None,
                          repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    codes = _csv_values(books, upper=True)
    return repository.monographs_for_remedy(remedy_id, codes)


@router.get("/mm/books/{code}/monographs/{title}", response_model=MMMonograph)
def monograph_by_title(code: str, title: str,
                       repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    result = repository.monograph_by_title(code, title)
    if result is None:
        raise HTTPException(status_code=404, detail="Monograph not found in this book.")
    return result


@router.get("/mm/search", response_model=list[MMSearchHit])
def search_mm(q: str = Query(..., min_length=1, max_length=300), books: Optional[str] = None,
              sections: Optional[str] = None, page: int = Query(1, ge=1),
              page_size: int = Query(20, ge=1, le=100),
              repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    if not q.strip():
        raise HTTPException(status_code=422, detail="Search query must contain non-whitespace text.")
    return repository.search_mm(q.strip(), _csv_values(books, upper=True), _csv_values(sections),
                                page_size, (page - 1) * page_size)


@router.get("/mm/compare", response_model=list[MMCompareRow])
def compare_mm(remedies: Optional[str] = None, remedy: Optional[int] = Query(None, ge=1),
               book: Optional[str] = None, books: Optional[str] = None, sections: Optional[str] = None,
               repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    if (remedies is None) == (remedy is None):
        raise HTTPException(status_code=422, detail="Provide either remedies or remedy.")
    if remedy is not None:
        ids = [remedy]
    else:
        try:
            ids = [int(value) for value in remedies.split(",") if value.strip()]
        except ValueError:
            raise HTTPException(status_code=422, detail="remedies must be comma-separated integer IDs.")
        if not ids or len(ids) > 8 or any(value < 1 for value in ids):
            raise HTTPException(status_code=422, detail="Provide between 1 and 8 positive remedy IDs.")
    if book and books:
        raise HTTPException(status_code=422, detail="Use either book or books, not both.")
    return repository.compare(ids, _csv_values(books, upper=True), book,
                              _csv_values(sections))


@router.get("/remedies", response_model=list[RemedyCard])
def search_remedies(q: str = Query(..., min_length=1, max_length=120),
                    limit: int = Query(30, ge=1, le=100),
                    repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    if not q.strip():
        raise HTTPException(status_code=422, detail="Search query must contain non-whitespace text.")
    return repository.search_remedies(q.strip(), limit)


@router.get("/remedies/{remedy_id}", response_model=RemedyCard)
def remedy_card(remedy_id: int, repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    result = repository.remedy_card(remedy_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Remedy not found.")
    return result


@router.get("/remedies/{remedy_id}/rubrics", response_model=list[RemedyRubric])
def remedy_rubrics(remedy_id: int, repertory: Optional[str] = None,
                   min_grade: int = Query(1, ge=1, le=3), limit: int = Query(100, ge=1, le=500),
                   repository: PostgresMateriaMedicaRepository = Depends(get_mm_repository)):
    return repository.remedy_rubrics(remedy_id, repertory, min_grade, limit)
