"""AI Research public contracts: evidence citations & privacy defaults (Phase 8 J1–J4)."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AIContextPolicyContract(BaseModel):
    """Privacy & budget guardrails excluding private user data unless explicitly opted in."""

    model_config = ConfigDict(frozen=True)

    allow_private_portfolio_data: bool = False
    allow_private_journal_data: bool = False
    max_tokens_per_request: int = Field(default=4096, ge=1)


class EvidenceCitationContract(BaseModel):
    """Mandatory provenance record attached to AI Research factual claims (REQ-043)."""

    model_config = ConfigDict(frozen=True)

    evidence_id: UUID
    source_title: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    published_at: datetime | None = None
    retrieved_at: datetime


class ResearchReportContract(BaseModel):
    """Structured AI report separating facts, calculations, interpretation, and unknowns."""

    model_config = ConfigDict(frozen=True)

    report_id: UUID
    provider_id: str = Field(min_length=1)
    model_id: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    generated_at: datetime
    citations: tuple[EvidenceCitationContract, ...] = ()


class AIResearchPort(Protocol):
    """Boundary port enforcing privacy opt-in and evidence provenance."""

    def default_context_policy(self) -> AIContextPolicyContract:
        """Return fail-closed privacy defaults for AI context assembly."""
        ...
