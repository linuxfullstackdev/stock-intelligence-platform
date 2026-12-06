"""Academy (LMS) public contracts (Phase 9 K1–K4, REQ-047, REQ-095, REQ-096)."""

from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ContentLifecycleState(StrEnum):
    """LMS authoring workflow states (REQ-048)."""

    DRAFT = "DRAFT"
    REVIEW = "REVIEW"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class LessonVersionContract(BaseModel):
    """Versioned lesson descriptor keeping learner progress coherent across edits (REQ-095)."""

    model_config = ConfigDict(frozen=True)

    lesson_id: UUID
    version: int = Field(ge=1)
    title: str = Field(min_length=1)
    lifecycle_state: ContentLifecycleState


class AcademyPort(Protocol):
    """Boundary port for LMS hierarchy, progress, and search-with-fallback."""

    def search_fallback_enabled(self) -> bool:
        """Confirm PostgreSQL fallback activates when Elasticsearch is unavailable (REQ-096)."""
        ...
