"""LangGraph workflow nodes for the four AI agents and ordinary coordinator/merge/report functions."""

import logging
from typing import Any, Optional

from langgraph.types import interrupt

from app.agents.architecture_reviewer import ArchitectureReviewerAgent
from app.agents.base import MissingAPIKeyError, format_user_facing_error
from app.agents.database_architect import DatabaseInfraArchitectAgent
from app.agents.requirements_analyst import RequirementsAnalystAgent
from app.agents.system_architect import SystemArchitectAgent
from app.graph.state import ArchWiseState
from app.services.report_generator import generate_architecture_report

logger = logging.getLogger(__name__)


class WorkflowNodes:
    """Container binding the four specialized AI agents and ordinary workflow nodes."""

    def __init__(
        self,
        *,
        requirements_analyst: Optional[RequirementsAnalystAgent] = None,
        system_architect: Optional[SystemArchitectAgent] = None,
        database_architect: Optional[DatabaseInfraArchitectAgent] = None,
        architecture_reviewer: Optional[ArchitectureReviewerAgent] = None,
    ) -> None:
        self.requirements_analyst = requirements_analyst or RequirementsAnalystAgent()
        self.system_architect = system_architect or SystemArchitectAgent()
        self.database_architect = database_architect or DatabaseInfraArchitectAgent()
        self.architecture_reviewer = architecture_reviewer or ArchitectureReviewerAgent()

    async def requirements_analyst_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Execute Agent 1: Requirements Analyst."""
        is_mock = bool(state.get("is_mock", False))
        try:
            spec = await self.requirements_analyst.run(
                user_input=state["user_input"],
                project_name_hint=state.get("project_name_hint"),
                expected_scale_hint=state.get("expected_scale_hint"),
                constraints_hint=state.get("constraints_hint"),
                preferred_tech_hint=state.get("preferred_tech_hint"),
                clarification_answers=state.get("clarification_answers"),
                is_mock=is_mock,
            )
            status = (
                "awaiting_clarification"
                if spec.needs_clarification and spec.open_questions and not state.get("clarification_answers")
                else "requirements_analyzed"
            )
            return {
                "requirements_spec": spec,
                "execution_status": status,
                "agent_statuses": {"requirements_analyst": "completed"},
                "execution_log": [
                    f"Requirements Analyst completed for '{spec.project_name}' "
                    f"(needs_clarification={spec.needs_clarification})."
                ],
                "error": None,
            }
        except MissingAPIKeyError as exc:
            logger.error("Requirements Analyst blocked due to missing API key: %s", exc)
            friendly = format_user_facing_error(exc)
            return {
                "execution_status": "failed",
                "agent_statuses": {"requirements_analyst": "failed"},
                "execution_log": [friendly],
                "error": friendly,
            }
        except Exception as exc:
            logger.exception("Requirements Analyst node failed")
            friendly = format_user_facing_error(exc, agent_label="Requirements Analyst")
            return {
                "execution_status": "failed",
                "agent_statuses": {"requirements_analyst": "failed"},
                "execution_log": [friendly],
                "error": friendly,
            }

    async def clarification_interrupt_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Pause workflow using LangGraph interrupt() until user supplies clarifications."""
        spec = state["requirements_spec"]
        assert spec is not None
        payload = {
            "type": "clarification_required",
            "reason": spec.clarification_reason or "Additional requirements clarification is needed.",
            "questions": spec.open_questions,
        }
        # LangGraph pauses here and persists state to the Neon PostgreSQL checkpoint.
        # On resume via Command(resume=answers), `answers` is returned directly.
        answers = interrupt(payload)
        return {
            "clarification_answers": str(answers),
            "execution_status": "analyzing_requirements",
            "execution_log": ["Received user clarification answers; re-running Requirements Analyst."],
        }

    async def design_dispatch_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Ordinary coordinator function preparing parallel execution of design agents."""
        return {
            "execution_status": "designing",
            "agent_statuses": {
                "system_architect": "running",
                "database_architect": "running",
            },
            "execution_log": [
                "Requirements validated. Dispatching System Architect and Database & Infrastructure Architect in parallel."
            ],
        }

    async def system_architect_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Execute Agent 2: System Architect."""
        is_mock = bool(state.get("is_mock", False))
        spec = state["requirements_spec"]
        assert spec is not None

        review = state.get("reviewer_feedback")
        revision_instructions = (
            review.revision_instructions.get("system_architect") if review else None
        )

        try:
            arch = await self.system_architect.run(
                requirements=spec,
                preferred_tech_hint=state.get("preferred_tech_hint"),
                revision_instructions=revision_instructions,
                previous_architecture=state.get("system_architecture"),
                is_mock=is_mock,
            )
            return {
                "system_architecture": arch,
                "agent_statuses": {"system_architect": "completed"},
                "execution_log": [
                    f"System Architect completed ({arch.architecture_style}, {len(arch.services)} services)."
                ],
            }
        except Exception as exc:
            logger.exception("System Architect node failed")
            friendly = format_user_facing_error(exc, agent_label="System Architect")
            return {
                "execution_status": "failed",
                "agent_statuses": {"system_architect": "failed"},
                "execution_log": [friendly],
                "error": friendly,
            }

    async def database_architect_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Execute Agent 3: Database & Infrastructure Architect."""
        is_mock = bool(state.get("is_mock", False))
        spec = state["requirements_spec"]
        assert spec is not None

        review = state.get("reviewer_feedback")
        revision_instructions = (
            review.revision_instructions.get("database_architect") if review else None
        )

        try:
            db_design = await self.database_architect.run(
                requirements=spec,
                preferred_tech_hint=state.get("preferred_tech_hint"),
                revision_instructions=revision_instructions,
                previous_design=state.get("database_infra_design"),
                is_mock=is_mock,
            )
            return {
                "database_infra_design": db_design,
                "agent_statuses": {"database_architect": "completed"},
                "execution_log": [
                    f"Database & Infrastructure Architect completed ({len(db_design.database_choices)} datastores, {len(db_design.schema_design)} schemas)."
                ],
            }
        except Exception as exc:
            logger.exception("Database & Infrastructure Architect node failed")
            friendly = format_user_facing_error(
                exc, agent_label="Database & Infrastructure Architect"
            )
            return {
                "execution_status": "failed",
                "agent_statuses": {"database_architect": "failed"},
                "execution_log": [friendly],
                "error": friendly,
            }

    async def merge_designs_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Ordinary non-LLM merging function combining parallel design outputs."""
        if state.get("error"):
            return {
                "execution_status": "failed",
                "execution_log": ["Merge aborted due to upstream design agent failure."],
            }

        sys_arch = state.get("system_architecture")
        db_design = state.get("database_infra_design")
        if sys_arch is None or db_design is None:
            msg = "Cannot merge designs: missing system_architecture or database_infra_design."
            return {
                "execution_status": "failed",
                "error": msg,
                "execution_log": [msg],
            }

        merged = {
            "architecture_style": sys_arch.architecture_style,
            "service_count": len(sys_arch.services),
            "service_names": [s.name for s in sys_arch.services],
            "database_technologies": [d.technology for d in db_design.database_choices],
            "schema_count": len(db_design.schema_design),
            "infrastructure_components": db_design.infrastructure_components,
        }
        return {
            "merged_architecture": merged,
            "execution_status": "reviewing",
            "agent_statuses": {"architecture_reviewer": "running"},
            "execution_log": [
                "Merged System Architecture and Database/Infrastructure Design for Architecture Reviewer."
            ],
        }

    async def architecture_reviewer_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Execute Agent 4: Architecture Reviewer."""
        is_mock = bool(state.get("is_mock", False))
        spec = state["requirements_spec"]
        sys_arch = state["system_architecture"]
        db_design = state["database_infra_design"]
        assert spec is not None and sys_arch is not None and db_design is not None

        revision_count = int(state.get("revision_count", 0))
        max_revisions = int(state.get("max_revisions", 3))

        try:
            review = await self.architecture_reviewer.run(
                requirements=spec,
                system_architecture=sys_arch,
                database_infra_design=db_design,
                revision_count=revision_count,
                max_revisions=max_revisions,
                is_mock=is_mock,
            )
            return {
                "reviewer_feedback": review,
                "agent_statuses": {"architecture_reviewer": "completed"},
                "execution_log": [
                    f"Architecture Reviewer decision: {review.approval_status.upper()} "
                    f"(score={review.overall_score}/100, severity={review.severity})."
                ],
            }
        except Exception as exc:
            logger.exception("Architecture Reviewer node failed")
            friendly = format_user_facing_error(exc, agent_label="Architecture Reviewer")
            return {
                "execution_status": "failed",
                "agent_statuses": {"architecture_reviewer": "failed"},
                "execution_log": [friendly],
                "error": friendly,
            }

    async def revision_dispatch_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Ordinary coordinator function incrementing revision_count and marking target agents."""
        new_count = int(state.get("revision_count", 0)) + 1
        review = state.get("reviewer_feedback")
        instructions = review.revision_instructions if review else {}

        targets: list[str] = []
        if "system_architect" in instructions:
            targets.append("system_architect")
        if "database_architect" in instructions:
            targets.append("database_architect")
        if not targets:
            targets = ["system_architect", "database_architect"]

        updated_statuses = {target: "revising" for target in targets}
        return {
            "revision_count": new_count,
            "execution_status": "revising",
            "agent_statuses": updated_statuses,
            "execution_log": [
                f"Revision {new_count} initiated. Routing feedback to: {', '.join(targets)}."
            ],
        }

    async def report_generator_node(self, state: ArchWiseState) -> dict[str, Any]:
        """Ordinary non-LLM report generator compiling the final Markdown architecture report."""
        spec = state["requirements_spec"]
        sys_arch = state["system_architecture"]
        db_design = state["database_infra_design"]
        review = state.get("reviewer_feedback")
        assert spec is not None and sys_arch is not None and db_design is not None

        revision_count = int(state.get("revision_count", 0))
        is_mock = bool(state.get("is_mock", False))

        report_md = generate_architecture_report(
            requirements=spec,
            system_architecture=sys_arch,
            database_infra_design=db_design,
            reviewer_feedback=review,
            revision_count=revision_count,
            is_mock=is_mock,
        )

        final_status = "completed"
        log_msg = "Final technical architecture report generated."
        if review and review.approval_status == "rejected":
            final_status = "completed_with_warnings"
            log_msg = (
                f"Maximum revision limit ({state.get('max_revisions', 3)}) reached. "
                "Generated final report with reviewer warnings."
            )

        return {
            "final_report": report_md,
            "execution_status": final_status,
            "execution_log": [log_msg],
        }
