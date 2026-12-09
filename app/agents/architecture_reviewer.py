"""Agent 4: Architecture Reviewer — critically evaluates combined designs and gates approval."""

import logging
from typing import Literal, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel, Field

from app.agents.base import KeyValueItem, invoke_structured_agent, kv_list_to_dict
from app.agents.mock_responses import mock_architecture_review
from app.config.settings import Settings
from app.schemas.architecture import DatabaseInfraDesign, SystemArchitecture
from app.schemas.requirements import RequirementsSpec
from app.schemas.review import ArchitectureReview, IdentifiedIssue

logger = logging.getLogger(__name__)

ARCHITECTURE_REVIEWER_PROMPT = """You are Agent 4 (Architecture Reviewer), a Distinguished Chief Architect and Security/Reliability Auditor.
Critically evaluate the combined architecture produced by the System Architect and Database & Infrastructure Architect against the Requirements Specification.

Evaluation Checklist:
1. Requirements Coverage: Are every functional requirement, user role, and non-functional SLA satisfied?
2. Security Weaknesses: Check authentication, RBAC, edge rate limiting, encryption, payment/PII isolation, and internal service trust.
3. Scalability Bottlenecks: Look for single points of failure, unindexed hot queries, synchronous call chains, or unsharded bottlenecks.
4. Cross-Agent Consistency: Do the System Architect's communication patterns, services, and data ownership match the Database & Infrastructure Architect's databases, schemas, messaging topics, and caching?
5. Appropriate Complexity: Flag over-engineering or unnecessary microservices/infrastructure for the stated scale.

Decision Rules:
- Set `approval_status = "rejected"` if you identify any critical or high-severity architectural flaw, inconsistency between system and data designs, or missing core requirement.
- When rejecting, populate `revision_instructions` with targeted, actionable instructions keyed by `"system_architect"` and/or `"database_architect"`, matching the `target_agent` of your `identified_issues`.
- Set `approval_status = "approved"` only when the architecture is coherent, secure, scalable, and free of critical/high unresolved issues."""


class _ArchitectureReviewLLMOutput(BaseModel):
    """Gemini-schema-safe structured model for ArchitectureReview."""

    approval_status: Literal["approved", "rejected"] = Field(...)
    overall_score: int = Field(..., ge=1, le=100)
    identified_issues: list[IdentifiedIssue] = Field(default_factory=list)
    severity: Literal["none", "low", "medium", "high", "critical"] = Field(...)
    recommendations: list[str] = Field(default_factory=list)
    revision_instructions: list[KeyValueItem] = Field(
        default_factory=list,
        description=(
            "Targeted revision instructions with key in {'system_architect', 'database_architect'}."
        ),
    )
    review_summary: str = Field(...)


def _to_domain_review(raw: _ArchitectureReviewLLMOutput) -> ArchitectureReview:
    """Convert Gemini-safe review output into ArchitectureReview."""
    instructions = kv_list_to_dict(raw.revision_instructions)
    # Normalize keys to canonical agent identifiers
    normalized: dict[str, str] = {}
    for key, val in instructions.items():
        lowered = key.strip().lower()
        if "system" in lowered:
            normalized["system_architect"] = val
        elif "data" in lowered or "infra" in lowered:
            normalized["database_architect"] = val
        elif "both" in lowered:
            normalized["system_architect"] = val
            normalized["database_architect"] = val

    return ArchitectureReview(
        approval_status=raw.approval_status,
        overall_score=raw.overall_score,
        identified_issues=raw.identified_issues,
        severity=raw.severity,
        recommendations=raw.recommendations,
        revision_instructions=normalized,
        review_summary=raw.review_summary,
    )


class ArchitectureReviewerAgent:
    """LLM-powered Agent 4: Architecture Reviewer."""

    def __init__(
        self,
        llm: Optional[BaseChatModel] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.llm = llm
        self.settings = settings

    async def run(
        self,
        *,
        requirements: RequirementsSpec,
        system_architecture: SystemArchitecture,
        database_infra_design: DatabaseInfraDesign,
        revision_count: int = 0,
        max_revisions: int = 3,
        is_mock: bool = False,
    ) -> ArchitectureReview:
        """Review the combined architecture and approve or reject with revision instructions."""
        if is_mock:
            logger.info("ArchitectureReviewerAgent running in explicit mock mode.")
            return mock_architecture_review(
                requirements=requirements,
                system_arch=system_architecture,
                db_design=database_infra_design,
                revision_count=revision_count,
            )

        user_prompt = (
            f"Revision Cycle: {revision_count} of {max_revisions}\n\n"
            f"1. Requirements Specification:\n{requirements.model_dump_json(indent=2)}\n\n"
            f"2. System Architecture:\n{system_architecture.model_dump_json(indent=2)}\n\n"
            f"3. Database & Infrastructure Design:\n{database_infra_design.model_dump_json(indent=2)}"
        )

        return await invoke_structured_agent(
            agent_name="ArchitectureReviewerAgent",
            system_prompt=ARCHITECTURE_REVIEWER_PROMPT,
            user_prompt=user_prompt,
            llm_schema=_ArchitectureReviewLLMOutput,
            converter=_to_domain_review,
            llm=self.llm,
            settings=self.settings,
        )
