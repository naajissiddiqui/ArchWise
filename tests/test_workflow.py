"""Tests for LangGraph orchestration: parallel execution, routing, revisions, limits, and checkpointing."""

import asyncio

import pytest
from langgraph.types import Command

from app.agents.mock_responses import (
    mock_database_infra_design,
    mock_requirements_analysis,
    mock_system_architecture,
)
from app.graph.nodes import WorkflowNodes
from app.graph.workflow import compile_in_memory_workflow
from app.schemas.review import ArchitectureReview, IdentifiedIssue


def _initial_state(user_input: str, *, max_revisions: int = 3) -> dict:
    return {
        "thread_id": "test-thread",
        "project_id": "test-project",
        "user_id": None,
        "is_mock": True,
        "user_input": user_input,
        "revision_count": 0,
        "max_revisions": max_revisions,
        "execution_status": "analyzing_requirements",
        "agent_statuses": {
            "requirements_analyst": "running",
            "system_architect": "pending",
            "database_architect": "pending",
            "architecture_reviewer": "pending",
        },
        "execution_log": ["Started test workflow."],
    }


@pytest.mark.asyncio
async def test_parallel_design_agents_and_approval_flow():
    """System Architect and Database Architect run in parallel in the same superstep and merge cleanly."""
    active_concurrent = 0
    max_concurrent = 0

    class ConcurrentTrackingSystemAgent:
        async def run(self, **kwargs):
            nonlocal active_concurrent, max_concurrent
            active_concurrent += 1
            max_concurrent = max(max_concurrent, active_concurrent)
            await asyncio.sleep(0.05)
            active_concurrent -= 1
            return mock_system_architecture(kwargs["requirements"], kwargs.get("revision_instructions"))

    class ConcurrentTrackingDatabaseAgent:
        async def run(self, **kwargs):
            nonlocal active_concurrent, max_concurrent
            active_concurrent += 1
            max_concurrent = max(max_concurrent, active_concurrent)
            await asyncio.sleep(0.05)
            active_concurrent -= 1
            return mock_database_infra_design(kwargs["requirements"], kwargs.get("revision_instructions"))

    nodes = WorkflowNodes(
        system_architect=ConcurrentTrackingSystemAgent(),
        database_architect=ConcurrentTrackingDatabaseAgent(),
    )
    graph = compile_in_memory_workflow(nodes=nodes)
    config = {"configurable": {"thread_id": "parallel-thread-1"}}

    result = await graph.ainvoke(
        _initial_state(
            "Build a food delivery platform similar to Swiggy supporting 100,000 users, "
            "real-time order tracking, restaurant management, payments, and notifications."
        ),
        config=config,
    )

    assert max_concurrent == 2, "Expected System Architect and Database Architect to execute concurrently."
    assert result["execution_status"] == "completed"
    assert result["agent_statuses"]["requirements_analyst"] == "completed"
    assert result["agent_statuses"]["system_architect"] == "completed"
    assert result["agent_statuses"]["database_architect"] == "completed"
    assert result["agent_statuses"]["architecture_reviewer"] == "completed"
    assert result["merged_architecture"]["service_count"] > 0
    assert result["final_report"] is not None
    assert "Technical Architecture Report" in result["final_report"]


@pytest.mark.asyncio
async def test_clarification_interrupt_and_resume():
    """Vague input interrupts at clarification checkpoint and resumes to completion via Command(resume=...)."""
    graph = compile_in_memory_workflow()
    config = {"configurable": {"thread_id": "clarify-thread-1"}}

    paused = await graph.ainvoke(_initial_state("Build an app"), config=config)
    snapshot = await graph.aget_state(config)
    assert snapshot.interrupts, "Expected workflow to pause on clarification interrupt."
    assert paused["requirements_spec"].needs_clarification is True

    resumed = await graph.ainvoke(
        Command(resume="A multi-tenant B2B invoicing SaaS for 50,000 SMBs with Stripe billing."),
        config=config,
    )
    assert resumed["execution_status"] == "completed"
    assert resumed["requirements_spec"].needs_clarification is False
    assert resumed["final_report"] is not None


@pytest.mark.asyncio
async def test_reviewer_rejection_selective_revision_and_approval():
    """Reviewer rejection routes revision instructions to targeted agent(s) and influences revised output."""
    sys_calls = 0
    db_calls = 0
    review_calls = 0

    class TrackingSystemAgent:
        async def run(self, **kwargs):
            nonlocal sys_calls
            sys_calls += 1
            return mock_system_architecture(kwargs["requirements"], kwargs.get("revision_instructions"))

    class TrackingDatabaseAgent:
        async def run(self, **kwargs):
            nonlocal db_calls
            db_calls += 1
            return mock_database_infra_design(kwargs["requirements"], kwargs.get("revision_instructions"))

    class RejectOnceReviewer:
        async def run(self, **kwargs):
            nonlocal review_calls
            review_calls += 1
            if review_calls == 1:
                return ArchitectureReview(
                    approval_status="rejected",
                    overall_score=64,
                    identified_issues=[
                        IdentifiedIssue(
                            title="Missing Idempotency Enforcement",
                            description="Order and payment endpoints require explicit idempotency enforcement.",
                            category="Reliability",
                            severity="high",
                            target_agent="system_architect",
                            recommendation="Enforce Idempotency-Key header validation at API Gateway.",
                        )
                    ],
                    severity="high",
                    recommendations=["Enforce Idempotency-Key header validation."],
                    revision_instructions={
                        "system_architect": "Add Idempotency-Key enforcement to API Gateway & Auth section."
                    },
                    review_summary="Needs idempotency update from System Architect.",
                )
            return ArchitectureReview(
                approval_status="approved",
                overall_score=93,
                identified_issues=[],
                severity="none",
                recommendations=[],
                revision_instructions={},
                review_summary="Revision addressed idempotency requirement.",
            )

    nodes = WorkflowNodes(
        system_architect=TrackingSystemAgent(),
        database_architect=TrackingDatabaseAgent(),
        architecture_reviewer=RejectOnceReviewer(),
    )
    graph = compile_in_memory_workflow(nodes=nodes)
    config = {"configurable": {"thread_id": "revision-thread-1"}}

    result = await graph.ainvoke(
        _initial_state("Build a payment-enabled marketplace platform for 100,000 users."),
        config=config,
    )

    assert review_calls == 2
    assert sys_calls == 2, "System Architect should run once initially + once on targeted revision."
    assert db_calls == 1, "Database Architect should NOT re-run when only System Architect was targeted."
    assert result["revision_count"] == 1
    assert result["execution_status"] == "completed"
    assert "Idempotency-Key" in result["system_architecture"].api_gateway_and_auth


@pytest.mark.asyncio
async def test_max_revision_limit_prevents_infinite_loop():
    """Workflow terminates cleanly after 3 revision attempts even if reviewer keeps rejecting."""
    review_calls = 0

    class AlwaysRejectReviewer:
        async def run(self, **kwargs):
            nonlocal review_calls
            review_calls += 1
            return ArchitectureReview(
                approval_status="rejected",
                overall_score=55,
                identified_issues=[
                    IdentifiedIssue(
                        title="Persistent Scale Concern",
                        description="Further partitioning requested.",
                        category="Scalability",
                        severity="high",
                        target_agent="both",
                        recommendation="Add regional sharding.",
                    )
                ],
                severity="high",
                recommendations=["Add regional sharding."],
                revision_instructions={
                    "system_architect": "Add multi-region edge routing.",
                    "database_architect": "Add regional database sharding.",
                },
                review_summary="Still requires multi-region sharding.",
            )

    nodes = WorkflowNodes(architecture_reviewer=AlwaysRejectReviewer())
    graph = compile_in_memory_workflow(nodes=nodes)
    config = {"configurable": {"thread_id": "max-rev-thread-1"}}

    result = await graph.ainvoke(
        _initial_state("Build a global streaming platform for 10M users.", max_revisions=3),
        config=config,
    )

    # Initial pass (rev 0) + 3 revisions (rev 1, 2, 3) => 4 total review evaluations
    assert review_calls == 4
    assert result["revision_count"] == 3
    assert result["execution_status"] == "completed_with_warnings"
    assert result["final_report"] is not None
