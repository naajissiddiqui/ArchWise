"""Pydantic schemas for Requirements Analyst output."""

from typing import Optional
from pydantic import BaseModel, Field


class RequirementsSpec(BaseModel):
    """Structured output produced by Agent 1: Requirements Analyst."""

    project_name: str = Field(..., description="Concise project name.")
    project_description: str = Field(
        ..., description="Clear summary of the software application and its core goals."
    )
    functional_requirements: list[str] = Field(
        default_factory=list,
        description="Core functional capabilities the system must support.",
    )
    non_functional_requirements: list[str] = Field(
        default_factory=list,
        description="Quality attributes such as latency, availability, security, and compliance.",
    )
    user_roles: list[str] = Field(
        default_factory=list,
        description="Distinct actors or personas interacting with the system.",
    )
    expected_scale: str = Field(
        ...,
        description="Expected user volume, concurrency, throughput, and data growth characteristics.",
    )
    constraints: list[str] = Field(
        default_factory=list,
        description="Technical, business, regulatory, or operational constraints.",
    )
    assumptions: list[str] = Field(
        default_factory=list,
        description="Explicit engineering assumptions made where details were unstated.",
    )
    open_questions: list[str] = Field(
        default_factory=list,
        description="Clarifying questions for ambiguous or missing requirements.",
    )
    needs_clarification: bool = Field(
        default=False,
        description=(
            "True only if the requirements are too ambiguous or incomplete to design a sound architecture without user input."
        ),
    )
    clarification_reason: Optional[str] = Field(
        default=None,
        description="Explanation of why clarification is required before proceeding, if applicable.",
    )
