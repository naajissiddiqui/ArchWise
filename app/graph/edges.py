"""Conditional routing functions for the ArchWise LangGraph workflow."""

from typing import Union

from langgraph.graph import END

from app.graph.state import ArchWiseState


def route_after_requirements(state: ArchWiseState) -> str:
    """Route after Requirements Analyst: error -> END, unclear -> clarification, clear -> design_dispatch."""
    if state.get("error"):
        return END

    spec = state.get("requirements_spec")
    if spec is None:
        return END

    already_clarified = bool(state.get("clarification_answers"))
    if spec.needs_clarification and spec.open_questions and not already_clarified:
        return "clarification_interrupt"

    return "design_dispatch"


def route_after_merge(state: ArchWiseState) -> str:
    """Route after merging parallel design outputs: error -> END, otherwise -> architecture_reviewer."""
    if state.get("error"):
        return END
    return "architecture_reviewer"


def route_after_review(state: ArchWiseState) -> str:
    """Route after Architecture Reviewer: approved or max revisions -> report_generator; rejected -> revision_dispatch."""
    if state.get("error"):
        return END

    review = state.get("reviewer_feedback")
    if review is None:
        return END

    if review.approval_status == "approved":
        return "report_generator"

    revision_count = int(state.get("revision_count", 0))
    max_revisions = int(state.get("max_revisions", 3))
    if revision_count >= max_revisions:
        return "report_generator"

    return "revision_dispatch"


def route_revision_targets(state: ArchWiseState) -> Union[str, list[str]]:
    """Route from revision_dispatch to one or both design agents in parallel."""
    review = state.get("reviewer_feedback")
    instructions = review.revision_instructions if review else {}

    targets: list[str] = []
    if "system_architect" in instructions:
        targets.append("system_architect")
    if "database_architect" in instructions:
        targets.append("database_architect")

    if not targets:
        return ["system_architect", "database_architect"]
    return targets
