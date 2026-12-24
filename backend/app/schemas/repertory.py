"""Request bodies for the versioned repertory API."""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel


class RepertorizeRequest(BaseModel):
    rubric_ids: List[int]
    weights: Optional[Dict[str, float]] = None


