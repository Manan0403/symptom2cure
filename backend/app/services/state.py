"""Application settings dependency for the PostgreSQL repertory API."""

from __future__ import annotations

from typing import Optional

from ..core.config import Settings, load_settings


class AppState:
    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or load_settings()


_state: Optional[AppState] = None


def get_state() -> AppState:
    """FastAPI dependency. Created on first use so importing the app stays cheap."""
    global _state
    if _state is None:
        _state = AppState()
    return _state
