"""Pydantic response models for Materia Medica and remedy reference endpoints."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class MMBook(BaseModel):
    book_id: int
    code: str
    title: str
    author: str
    year: Optional[int] = None
    edition: Optional[str] = None
    source_url: Optional[str] = None
    attribution: str
    has_sections: bool
    monograph_count: int


class MMIndexEntry(BaseModel):
    monograph_id: int
    remedy_id: Optional[int] = None
    abbreviation: Optional[str] = None
    title: str
    common_name: Optional[str] = None
    sort_order: int


class MMSection(BaseModel):
    section_key: str
    section_title: str
    ordinal: int
    body_html: str
    body_text: str


class MMMonograph(BaseModel):
    monograph_id: int
    book_code: str
    book_title: str
    attribution: str
    remedy_id: Optional[int] = None
    abbreviation: Optional[str] = None
    title: str
    common_name: Optional[str] = None
    source_url: Optional[str] = None
    sections: list[MMSection]


class MMSearchHit(BaseModel):
    monograph_id: int
    remedy_id: Optional[int] = None
    abbreviation: Optional[str] = None
    remedy_name: Optional[str] = None
    monograph_title: str
    book_code: str
    book_title: str
    section_key: str
    section_title: str
    headline: str
    rank: float


class MMCompareRow(BaseModel):
    remedy_id: int
    abbreviation: str
    full_name: str
    book_code: str
    monograph_title: str
    section_key: Optional[str] = None
    section_title: Optional[str] = None
    body_html: Optional[str] = None
    body_text: Optional[str] = None
    ordinal: Optional[int] = None


class RemedyCard(BaseModel):
    remedy_id: int
    abbreviation: str
    full_name: str
    common_name: Optional[str] = None
    kingdom: Optional[str] = None
    aliases: list[dict[str, str]] = Field(default_factory=list)
    materia_medica: list[dict[str, Any]] = Field(default_factory=list)


class RemedyRubric(BaseModel):
    rubric_id: int
    repertory_code: str
    chapter: str
    name: str
    path: str
    grade: int

