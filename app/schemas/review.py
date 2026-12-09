"""Pydantic schemas for Architecture Reviewer output."""

from typing import Literal
from pydantic import BaseModel, Field, model_validator


class IdentifiedIssue(BaseModel):
    """A specific architectural weakness, inconsistency, or risk identified by the reviewer."""

    title: str = Field(..., description="Short issue title.")
    description: str = Field(..., description="Detailed explanation of the architectural issue.")
    category: str = Field(
        ...,
        description="Category such as Security, Scalability, Consistency, Complexity, Reliability, or Requirements.",
    )
    severity: Literal["low", "medium", "high", "critical"] = Field(
        ..., description="Severity level of this issue."
    )
    target_agent: Literal["system_architect", "database_architect", "both"] = Field(
        ...,
        description="Which design agent should address this issue.",
    )
    recommendation: str = Field(..., description="Concrete action to resolve the issue.")


class ArchitectureReview(BaseModel):
    """Structured output produced by Agent 4: Architecture Reviewer."""

    approval_status: Literal["approved", "rejected"] = Field(
        ..., description="Whether the proposed architecture is approved or requires revision."
    )
    overall_score: int = Field(
        ...,
        ge=1,
        le=100,
        description="Overall architecture quality score from 1 to 100.",
    )
    identified_issues: list[IdentifiedIssue] = Field(
        default_factory=list,
        description="Issues detected in requirements coverage, security, scalability, or consistency.",
    )
    severity: Literal["none", "low", "medium", "high", "critical"] = Field(
        ...,
        description="Highest overall severity across identified issues ('none' if no issues).",
    )
    recommendations: list[str] = Field(
        default_factory=list,
        description="High-level architectural improvements recommended by the reviewer.",
    )
    revision_instructions: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Targeted revision instructions keyed by agent name ('system_architect' and/or 'database_architect')."
        ),
    )
    review_summary: str = Field(
        ...,
        description="Executive summary of the architectural evaluation and approval rationale.",
    )

    @model_validator(mode="after")
    def ensure_consistent_revision_targets(self) -> "ArchitectureReview":
        """Ensure rejected reviews provide actionable revision instructions."""
        if self.approval_status == "rejected" and not self.revision_instructions:
            # Derive instructions from identified issues or recommendations so revisions are never empty
            sys_notes: list[str] = []
            db_notes: list[str] = []
            for issue in self.identified_issues:
                note = f"[{issue.severity.upper()}] {issue.title}: {issue.recommendation}"
                if issue.target_agent in ("system_architect", "both"):
                    sys_notes.append(note)
                if issue.target_agent in ("database_architect", "both"):
                    db_notes.append(note)
            if sys_notes:
                self.revision_instructions["system_architect"] = "\n".join(sys_notes)
            if db_notes:
                self.revision_instructions["database_architect"] = "\n".join(db_notes)
            if not self.revision_instructions:
                fallback = "; ".join(self.recommendations) or self.review_summary
                self.revision_instructions["system_architect"] = fallback
                self.revision_instructions["database_architect"] = fallback
        return self
