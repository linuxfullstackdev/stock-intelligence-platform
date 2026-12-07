"""Edge LLM provider adapter contracts encapsulated strictly inside ai_research (ADR-004)."""

from sip_platform.domains.ai_research.adapters.base import AIProviderAdapter, AIProviderKind

__all__ = ["AIProviderAdapter", "AIProviderKind"]
