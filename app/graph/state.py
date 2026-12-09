"""Shared LangGraph workflow state definition and reducers."""

import operator
from typing import Annotated, Any, Optional
from typing_extensions import TypedDict

from app.schemas.architecture import DatabaseInfraDesign, SystemArchitecture
from app.schemas.requirements import RequirementsSpec
from app.schemas.review import ArchitectureReview


def merge_dicts(left: Optional[dict[str, str]], right: Optional[dict[str, str]]) -> dict[str, str]:
    """Reducer that safely merges parallel dictionary updates (e.g., agent statuses)."""
    merged: dict[str, str] = {}
    if left:
        merged.update(left)
    if right:
        merged.update(right)
    return merged


class ArchWiseState(TypedDict, total=False):
    """Shared LangGraph state flowing across all workflow nodes and checkpoints."""

    # Identifiers & Mode
    thread_id: str
    project_id: Optional[str]
    user_id: Optional[str]
    is_mock: bool

    # User Input & Hints
    user_input: str
    project_name_hint: Optional[str]
    expected_scale_hint: Optional[str]
    constraints_hint: Optional[str]
    preferred_tech_hint: Optional[str]
    clarification_answers: Optional[str]

    # Four Specialized AI Agent Outputs
    requirements_spec: Optional[RequirementsSpec]
    system_architecture: Optional[SystemArchitecture]
    database_infra_design: Optional[DatabaseInfraDesign]
    reviewer_feedback: Optional[ArchitectureReview]

    # Ordinary Coordinator / Merge / Output Fields
    merged_architecture: Optional[dict[str, Any]]
    revision_count: int
    max_revisions: int
    final_report: Optional[str]

    # Observability & Error Handling
    execution_status: str
    agent_statuses: Annotated[dict[str, str], merge_dicts]
    execution_log: Annotated[list[str], operator.add]
    error: Optional[str]
