"""Request body for the combined analysis API (plan §4.1)."""

from __future__ import annotations

from typing import Dict, List, Literal

from pydantic import BaseModel, Field, field_validator, model_validator
from typing_extensions import Annotated

Code = Annotated[str, Field(pattern=r"^\s*[A-Za-z_]{1,40}\s*$")]
Weight = Annotated[float, Field(gt=0, le=10, allow_inf_nan=False)]


class AnalysisRubric(BaseModel):
    rubric_id: int = Field(gt=0, le=2_147_483_647)
    importance: int = Field(default=1, ge=1, le=4)
    eliminative: bool = False


class AnalysisRequest(BaseModel):
    rubrics: List[AnalysisRubric] = Field(min_length=1, max_length=100)
    mode: Literal["single", "combined"] = "combined"
    repertories: List[Code] = Field(default=["KENT", "BOERICKE_REP"], min_length=1, max_length=5)
    repertory_weights: Dict[str, Weight] = Field(default_factory=dict)
    agreement_bonus: float = Field(default=0.25, ge=0, le=10, allow_inf_nan=False)
    sort: Literal["coverage_then_score", "score"] = "coverage_then_score"
    # Points for each printed grade. Only for single mode: combined mode compares grades between books.
    grade_weights: Dict[int, Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]] = Field(default_factory=dict)

    @field_validator("repertories")
    @classmethod
    def normalize_codes(cls, codes: List[str]) -> List[str]:
        return list(dict.fromkeys(code.strip().upper() for code in codes))

    @field_validator("repertory_weights")
    @classmethod
    def normalize_weight_codes(cls, weights: Dict[str, float]) -> Dict[str, float]:
        return {code.strip().upper(): weight for code, weight in weights.items()}

    @model_validator(mode="after")
    def check_combination(self) -> "AnalysisRequest":
        ids = [row.rubric_id for row in self.rubrics]
        if len(ids) != len(set(ids)):
            raise ValueError("Each rubric can be listed only once.")
        if not set(self.repertory_weights) <= set(self.repertories):
            raise ValueError("repertory_weights may only name the chosen repertories.")
        if self.mode == "single" and len(self.repertories) != 1:
            raise ValueError("Single mode needs exactly one repertory.")
        if self.mode == "combined" and self.grade_weights:
            raise ValueError("grade_weights can only be used in single mode.")
        return self
