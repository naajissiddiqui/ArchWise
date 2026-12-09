"""Agent 2: System Architect — designs application topology, services, APIs, and diagrams."""

import logging
import re
from typing import Optional

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel, Field

from app.agents.base import KeyValueItem, invoke_structured_agent, kv_list_to_dict
from app.agents.mock_responses import mock_system_architecture
from app.config.settings import Settings
from app.schemas.architecture import (
    APIEndpointSpec,
    CommunicationPattern,
    ServiceDefinition,
    SystemArchitecture,
)
from app.schemas.requirements import RequirementsSpec

logger = logging.getLogger(__name__)

SYSTEM_ARCHITECT_PROMPT = """You are Agent 2 (System Architect), a Principal Distributed Systems & Software Architect.
Design a cohesive, production-grade application architecture tailored strictly to the provided requirements specification.

Responsibilities:
1. Evaluate and select the best-fit architecture style (Monolith, Modular Monolith, Microservices, or Hybrid) based on expected scale, team/operational complexity, and domain boundaries. Do NOT default blindly to microservices for small-scale apps, nor force a monolith when independent scaling is essential.
2. Define clear service or module boundaries, owned data, exposed APIs, and dependencies.
3. Define inter-service and client-server communication patterns (REST, GraphQL, gRPC, WebSockets, or async events) with clear justifications.
4. Design representative API contracts, API gateway policies, rate limiting, and authentication/authorization architecture.
5. Recommend appropriate application technologies aligned with constraints and preferred technologies.
6. Generate a clean, syntactically valid Mermaid.js system diagram (`flowchart TD` or `flowchart LR`). Do NOT wrap the Mermaid code in markdown backticks. Quote node labels containing spaces or punctuation like `GW["API Gateway"]`.
7. Explain the design rationale and concrete architectural trade-offs.

When revision instructions from the Architecture Reviewer are provided, address every raised issue directly and update affected components, communication patterns, security controls, and diagrams."""


class _SystemArchitectureLLMOutput(BaseModel):
    """Gemini-schema-safe structured model for SystemArchitecture."""

    architecture_style: str = Field(..., description="Chosen architecture style and brief summary.")
    services: list[ServiceDefinition] = Field(default_factory=list)
    service_responsibilities: list[KeyValueItem] = Field(
        default_factory=list,
        description="List of service/module names and their concise responsibility.",
    )
    communication_patterns: list[CommunicationPattern] = Field(default_factory=list)
    api_design: list[APIEndpointSpec] = Field(default_factory=list)
    api_gateway_and_auth: str = Field(...)
    technology_recommendations: list[KeyValueItem] = Field(
        default_factory=list,
        description="Recommended technologies keyed by layer (e.g., API Gateway, Backend, Auth, Events).",
    )
    architecture_diagram: str = Field(
        ...,
        description="Valid Mermaid.js flowchart diagram without markdown code fences.",
    )
    design_rationale: str = Field(...)
    trade_offs: list[str] = Field(default_factory=list)


def _strip_mermaid_fences(diagram: str) -> str:
    """Remove accidental markdown code fences from Mermaid output."""
    cleaned = diagram.strip()
    cleaned = re.sub(r"^```(?:mermaid)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _to_domain_model(raw: _SystemArchitectureLLMOutput) -> SystemArchitecture:
    """Convert Gemini-safe output schema into SystemArchitecture."""
    responsibilities = kv_list_to_dict(raw.service_responsibilities)
    if not responsibilities and raw.services:
        responsibilities = {svc.name: svc.responsibility for svc in raw.services}

    return SystemArchitecture(
        architecture_style=raw.architecture_style,
        services=raw.services,
        service_responsibilities=responsibilities,
        communication_patterns=raw.communication_patterns,
        api_design=raw.api_design,
        api_gateway_and_auth=raw.api_gateway_and_auth,
        technology_recommendations=kv_list_to_dict(raw.technology_recommendations),
        architecture_diagram=_strip_mermaid_fences(raw.architecture_diagram),
        design_rationale=raw.design_rationale,
        trade_offs=raw.trade_offs,
    )


class SystemArchitectAgent:
    """LLM-powered Agent 2: System Architect."""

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
        preferred_tech_hint: Optional[str] = None,
        revision_instructions: Optional[str] = None,
        previous_architecture: Optional[SystemArchitecture] = None,
        is_mock: bool = False,
    ) -> SystemArchitecture:
        """Design or revise the application system architecture."""
        if is_mock:
            logger.info("SystemArchitectAgent running in explicit mock mode.")
            return mock_system_architecture(
                requirements=requirements,
                revision_instructions=revision_instructions,
            )

        prompt_parts = [
            f"Requirements Specification (JSON):\n{requirements.model_dump_json(indent=2)}"
        ]
        if preferred_tech_hint:
            prompt_parts.append(f"Preferred Technologies Hint: {preferred_tech_hint}")
        if revision_instructions:
            prompt_parts.append(
                f"REVIEWER REVISION INSTRUCTIONS (MUST ADDRESS):\n{revision_instructions}"
            )
        if previous_architecture:
            prompt_parts.append(
                f"Previous System Architecture to Revise:\n{previous_architecture.model_dump_json(indent=2)}"
            )

        return await invoke_structured_agent(
            agent_name="SystemArchitectAgent",
            system_prompt=SYSTEM_ARCHITECT_PROMPT,
            user_prompt="\n\n".join(prompt_parts),
            llm_schema=_SystemArchitectureLLMOutput,
            converter=_to_domain_model,
            llm=self.llm,
            settings=self.settings,
        )
