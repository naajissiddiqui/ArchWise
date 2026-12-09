"""LangGraph StateGraph construction, compilation, and Neon PostgreSQL checkpointing."""

import logging
from typing import Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg_pool import AsyncConnectionPool

from app.graph.edges import (
    route_after_merge,
    route_after_requirements,
    route_after_review,
    route_revision_targets,
)
from app.graph.nodes import WorkflowNodes
from app.graph.state import ArchWiseState

logger = logging.getLogger(__name__)


def build_workflow_graph(nodes: Optional[WorkflowNodes] = None) -> StateGraph:
    """Construct the uncompiled ArchWise LangGraph StateGraph."""
    wf_nodes = nodes or WorkflowNodes()

    builder = StateGraph(ArchWiseState)

    # Register nodes (4 specialized AI agents + ordinary workflow functions)
    builder.add_node("requirements_analyst", wf_nodes.requirements_analyst_node)
    builder.add_node("clarification_interrupt", wf_nodes.clarification_interrupt_node)
    builder.add_node("design_dispatch", wf_nodes.design_dispatch_node)
    builder.add_node("system_architect", wf_nodes.system_architect_node)
    builder.add_node("database_architect", wf_nodes.database_architect_node)
    builder.add_node("merge_designs", wf_nodes.merge_designs_node)
    builder.add_node("architecture_reviewer", wf_nodes.architecture_reviewer_node)
    builder.add_node("revision_dispatch", wf_nodes.revision_dispatch_node)
    builder.add_node("report_generator", wf_nodes.report_generator_node)

    # Entry edge
    builder.add_edge(START, "requirements_analyst")

    # Conditional routing after Requirements Analyst
    builder.add_conditional_edges(
        "requirements_analyst",
        route_after_requirements,
        {
            "clarification_interrupt": "clarification_interrupt",
            "design_dispatch": "design_dispatch",
            END: END,
        },
    )

    # Resume clarification loop back into Requirements Analyst
    builder.add_edge("clarification_interrupt", "requirements_analyst")

    # Parallel fan-out from design_dispatch -> System Architect & Database/Infra Architect
    builder.add_edge("design_dispatch", "system_architect")
    builder.add_edge("design_dispatch", "database_architect")

    # Fan-in to ordinary merge function
    builder.add_edge("system_architect", "merge_designs")
    builder.add_edge("database_architect", "merge_designs")

    # Merge -> Architecture Reviewer (or END on failure)
    builder.add_conditional_edges(
        "merge_designs",
        route_after_merge,
        {
            "architecture_reviewer": "architecture_reviewer",
            END: END,
        },
    )

    # Conditional routing after Architecture Reviewer
    builder.add_conditional_edges(
        "architecture_reviewer",
        route_after_review,
        {
            "report_generator": "report_generator",
            "revision_dispatch": "revision_dispatch",
            END: END,
        },
    )

    # Selective or parallel revision fan-out
    builder.add_conditional_edges(
        "revision_dispatch",
        route_revision_targets,
        {
            "system_architect": "system_architect",
            "database_architect": "database_architect",
        },
    )

    # Report generator -> END
    builder.add_edge("report_generator", END)

    return builder


def compile_in_memory_workflow(nodes: Optional[WorkflowNodes] = None):
    """Compile the ArchWise StateGraph with an in-memory checkpointer for isolated unit tests."""
    builder = build_workflow_graph(nodes=nodes)
    return builder.compile(checkpointer=MemorySaver())


def compile_postgres_workflow(
    pool: AsyncConnectionPool,
    nodes: Optional[WorkflowNodes] = None,
):
    """Compile the ArchWise StateGraph backed by Neon PostgreSQL AsyncPostgresSaver."""
    checkpointer = AsyncPostgresSaver(pool)
    builder = build_workflow_graph(nodes=nodes)
    return builder.compile(checkpointer=checkpointer)
