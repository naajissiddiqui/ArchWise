"""Agent 3: Database & Infrastructure Architect — designs data stores, schemas, caching, queues, and infra."""

import logging
import re
from typing import Optional

from langchain_core.language_models.chat_models import BaseChatModel

from app.agents.base import invoke_structured_agent
from app.agents.mock_responses import mock_database_infra_design
from app.config.settings import Settings
from app.schemas.architecture import DatabaseInfraDesign
from app.schemas.requirements import RequirementsSpec

logger = logging.getLogger(__name__)

DATABASE_INFRA_PROMPT = """You are Agent 3 (Database & Infrastructure Architect), a Principal Data & Cloud Infrastructure Architect.
Design the persistence layer, schemas, indexing, caching, event/message streaming, cloud deployment topology, scaling strategy, and reliability architecture for the given requirements.

Responsibilities:
1. Select appropriate database engines (relational, document, key-value, graph, search, or time-series) justified by access patterns, consistency needs, and scale.
2. Design core schemas (tables/collections, key columns, primary keys, relationships, and critical indexes).
3. Generate a clean, syntactically valid Mermaid.js `erDiagram` representing the core data entities and relationships. Do NOT wrap the diagram in markdown code fences.
4. Define caching strategy (cache pattern, TTLs, invalidation, stampede/hot-key mitigation).
5. Define messaging and event-driven strategy (queues/topics, partitioning, delivery guarantees, idempotency, Dead Letter Queues).
6. Specify infrastructure components, deployment architecture (containers/serverless/Kubernetes, multi-AZ, CI/CD, observability), horizontal vs. vertical scaling, and reliability/DR (backups, PITR, failover, circuit breakers).

When revision instructions from the Architecture Reviewer are provided, address every issue directly and update schemas, indexes, caching, messaging, or infrastructure controls accordingly."""


def _clean_er_diagram(design: DatabaseInfraDesign) -> DatabaseInfraDesign:
    """Strip accidental markdown code fences from the ER diagram."""
    cleaned = design.entity_relationship_diagram.strip()
    cleaned = re.sub(r"^```(?:mermaid)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    design.entity_relationship_diagram = cleaned.strip()
    return design


class DatabaseInfraArchitectAgent:
    """LLM-powered Agent 3: Database & Infrastructure Architect."""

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
        previous_design: Optional[DatabaseInfraDesign] = None,
        is_mock: bool = False,
    ) -> DatabaseInfraDesign:
        """Design or revise the database and cloud infrastructure architecture."""
        if is_mock:
            logger.info("DatabaseInfraArchitectAgent running in explicit mock mode.")
            return mock_database_infra_design(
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
        if previous_design:
            prompt_parts.append(
                f"Previous Database & Infra Design to Revise:\n{previous_design.model_dump_json(indent=2)}"
            )

        return await invoke_structured_agent(
            agent_name="DatabaseInfraArchitectAgent",
            system_prompt=DATABASE_INFRA_PROMPT,
            user_prompt="\n\n".join(prompt_parts),
            llm_schema=DatabaseInfraDesign,
            converter=_clean_er_diagram,
            llm=self.llm,
            settings=self.settings,
        )
