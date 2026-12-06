"""BYOK/Ollama AI provider adapter protocol (implementation scoped to J2)."""

from enum import StrEnum
from typing import Protocol

from sip_platform.domains.ai_research.contracts import AIContextPolicyContract


class AIProviderKind(StrEnum):
    """Supported BYOK/owner and local model runtimes (ADR-004)."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    OLLAMA = "ollama"


class AIProviderAdapter(Protocol):
    """Edge adapter contract enforcing fail-closed context policy before external LLM calls."""

    provider_kind: AIProviderKind

    def generate_explanation(
        self,
        *,
        prompt_text: str,
        policy: AIContextPolicyContract,
    ) -> str:
        """Send sanitized prompt text respecting token caps and consent flags."""
        ...
