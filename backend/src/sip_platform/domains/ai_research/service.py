"""AI Research service skeleton (implementation scoped to J1–J4)."""

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.ai_research.contracts import AIContextPolicyContract


class AIResearchService(BaseDomainService):
    """Skeleton service boundary isolating LLM providers behind evidence and privacy policies."""

    domain_key = "ai_research"

    def default_context_policy(self) -> AIContextPolicyContract:
        return AIContextPolicyContract()
