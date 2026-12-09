"""Agent 1: Requirements Analyst — analyzes natural-language specs into RequirementsSpec."""

import logging
from typing import Optional

from langchain_core.language_models.chat_models import BaseChatModel

from app.agents.base import invoke_structured_agent
from app.agents.mock_responses import mock_requirements_analysis
from app.config.settings import Settings
from app.schemas.requirements import RequirementsSpec

logger = logging.getLogger(__name__)

REQUIREMENTS_SYSTEM_PROMPT = """You are Agent 1 (Requirements Analyst), a Principal Product & Systems Analyst.
Your job is to transform a user's natural-language software description into a rigorous, structured requirements specification.

Responsibilities:
1. Extract concrete functional requirements covering all core user journeys.
2. Derive realistic non-functional requirements (latency, availability, throughput, security, compliance, observability).
3. Identify distinct user roles/personas and their primary workflows.
4. Quantify or characterize expected traffic and scalability requirements based on the prompt and any scale hints.
5. Capture technical, regulatory, and operational constraints.
6. Document explicit engineering assumptions for any unstated operational details.
7. List open questions for ambiguous or missing details.

Clarity Gate (`needs_clarification`):
- Set `needs_clarification = true` ONLY when the input is severely underspecified (for example, a single vague sentence with no clear domain, user workflows, or system purpose) AND no clarification answers have been provided yet.
- If the user describes a recognizable application domain and core capabilities (even if exact SLA numbers or minor preferences are unstated), set `needs_clarification = false`, document reasonable assumptions in `assumptions`, and place non-blocking follow-ups in `open_questions`.
- If `clarification_answers` are provided, integrate them into the requirements and set `needs_clarification = false`.

Never fabricate benchmark numbers as measured facts; frame targets clearly as design goals or requirements."""


class RequirementsAnalystAgent:
    """LLM-powered Agent 1: Requirements Analyst."""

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
        user_input: str,
        project_name_hint: Optional[str] = None,
        expected_scale_hint: Optional[str] = None,
        constraints_hint: Optional[str] = None,
        preferred_tech_hint: Optional[str] = None,
        clarification_answers: Optional[str] = None,
        is_mock: bool = False,
    ) -> RequirementsSpec:
        """Analyze requirements and return a validated RequirementsSpec."""
        if is_mock:
            logger.info("RequirementsAnalystAgent running in explicit mock mode.")
            return mock_requirements_analysis(
                user_input=user_input,
                project_name_hint=project_name_hint,
                expected_scale_hint=expected_scale_hint,
                constraints_hint=constraints_hint,
                preferred_tech_hint=preferred_tech_hint,
                clarification_answers=clarification_answers,
            )

        sections = [f"Application Description:\n{user_input.strip()}"]
        if project_name_hint:
            sections.append(f"Suggested Project Name: {project_name_hint}")
        if expected_scale_hint:
            sections.append(f"Expected Scale / Users: {expected_scale_hint}")
        if constraints_hint:
            sections.append(f"Technical / Business Constraints: {constraints_hint}")
        if preferred_tech_hint:
            sections.append(f"Preferred Technologies: {preferred_tech_hint}")
        if clarification_answers:
            sections.append(f"User Clarification Answers:\n{clarification_answers}")

        user_prompt = "\n\n".join(sections)

        return await invoke_structured_agent(
            agent_name="RequirementsAnalystAgent",
            system_prompt=REQUIREMENTS_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            llm_schema=RequirementsSpec,
            llm=self.llm,
            settings=self.settings,
        )
