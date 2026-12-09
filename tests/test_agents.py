"""Unit tests for the four specialized AI agents, structured outputs, retries, and error handling."""

import pytest

from app.agents.architecture_reviewer import ArchitectureReviewerAgent
from app.agents.base import (
    AgentExecutionError,
    MissingAPIKeyError,
    format_user_facing_error,
)
from app.agents.database_architect import DatabaseInfraArchitectAgent
from app.agents.requirements_analyst import RequirementsAnalystAgent
from app.agents.system_architect import SystemArchitectAgent
from app.config.settings import Settings
from app.schemas.architecture import DatabaseInfraDesign, SystemArchitecture
from app.schemas.requirements import RequirementsSpec
from app.schemas.review import ArchitectureReview
from tests.conftest import FakeChatModel


@pytest.mark.asyncio
async def test_requirements_analyst_mock_clear_and_vague():
    """Agent 1 produces valid RequirementsSpec for clear input and flags vague input."""
    agent = RequirementsAnalystAgent()

    clear_spec = await agent.run(
        user_input=(
            "Build a food delivery platform similar to Swiggy supporting 100,000 users, "
            "real-time order tracking, restaurant management, payments, delivery partner management, and notifications."
        ),
        is_mock=True,
    )
    assert isinstance(clear_spec, RequirementsSpec)
    assert clear_spec.needs_clarification is False
    assert len(clear_spec.functional_requirements) >= 5
    assert len(clear_spec.user_roles) >= 3

    vague_spec = await agent.run(user_input="Build an app", is_mock=True)
    assert vague_spec.needs_clarification is True
    assert len(vague_spec.open_questions) >= 1

    clarified_spec = await agent.run(
        user_input="Build an app",
        clarification_answers="On-demand grocery delivery for 50k users with Stripe payments.",
        is_mock=True,
    )
    assert clarified_spec.needs_clarification is False


@pytest.mark.asyncio
async def test_system_architect_structured_conversion_and_revision():
    """Agent 2 converts Gemini-safe KeyValueItem lists into dicts and integrates revision instructions."""
    seen_prompts: list[str] = []

    def handler(schema, messages, call_num):
        seen_prompts.append(str(messages[-1].content))
        return schema(
            architecture_style="Modular Monolith",
            service_responsibilities=[
                {"key": "Orders Module", "value": "Order lifecycle & checkout"},
                {"key": "Tracking Module", "value": "Real-time location streaming"},
            ],
            technology_recommendations=[
                {"key": "Backend", "value": "Python FastAPI"},
                {"key": "Gateway", "value": "Envoy"},
            ],
            api_gateway_and_auth="Envoy Gateway with RS256 JWT and sliding-window rate limits.",
            architecture_diagram='```mermaid\nflowchart TD\n  C["Client"] --> GW["API Gateway"]\n```',
            design_rationale="Modular monolith balances simplicity and clear bounded contexts.",
            trade_offs=["Single deployment unit requires disciplined module boundaries."],
        )

    fake_llm = FakeChatModel(handler)
    agent = SystemArchitectAgent(llm=fake_llm, settings=Settings(ARCHWISE_MOCK_MODE=False))
    req = await RequirementsAnalystAgent().run(
        user_input="Build a food delivery platform supporting 100,000 users.", is_mock=True
    )

    arch = await agent.run(
        requirements=req,
        revision_instructions="Add mTLS between internal modules and explicit rate limits.",
        is_mock=False,
    )
    assert isinstance(arch, SystemArchitecture)
    assert arch.service_responsibilities["Orders Module"] == "Order lifecycle & checkout"
    assert arch.technology_recommendations["Backend"] == "Python FastAPI"
    assert not arch.architecture_diagram.startswith("```")
    assert "REVIEWER REVISION INSTRUCTIONS" in seen_prompts[0]


@pytest.mark.asyncio
async def test_database_architect_strips_fences_and_validates():
    """Agent 3 produces validated DatabaseInfraDesign and cleans Mermaid fences."""

    def handler(schema, messages, call_num):
        return schema(
            database_choices=[],
            schema_design=[],
            entity_relationship_diagram="```mermaid\nerDiagram\n  USERS ||--o{ ORDERS : places\n```",
            caching_strategy="Cache-aside with TTL jitter.",
            messaging_strategy="Transactional outbox with DLQ.",
            infrastructure_components=["Managed Kubernetes", "Neon PostgreSQL"],
            deployment_architecture="Multi-AZ container deployment.",
            scaling_strategy="Horizontal pod autoscaling + read replicas.",
            reliability_considerations="Continuous WAL archiving and PITR.",
        )

    agent = DatabaseInfraArchitectAgent(llm=FakeChatModel(handler))
    req = await RequirementsAnalystAgent().run(
        user_input="Build an e-commerce platform with 50k users.", is_mock=True
    )
    design = await agent.run(requirements=req, is_mock=False)
    assert isinstance(design, DatabaseInfraDesign)
    assert design.entity_relationship_diagram.startswith("erDiagram")


@pytest.mark.asyncio
async def test_architecture_reviewer_rejection_normalizes_revision_targets():
    """Agent 4 normalizes revision_instructions keys and validates rejection state."""

    def handler(schema, messages, call_num):
        return schema(
            approval_status="rejected",
            overall_score=62,
            identified_issues=[
                {
                    "title": "Unauthenticated WebSocket Edge",
                    "description": "Tracking WebSocket lacks JWT handshake verification.",
                    "category": "Security",
                    "severity": "critical",
                    "target_agent": "system_architect",
                    "recommendation": "Require signed JWT token validation during WebSocket upgrade.",
                }
            ],
            severity="critical",
            recommendations=["Enforce JWT handshake validation on WSS endpoints."],
            revision_instructions=[
                {"key": "System Architect", "value": "Add JWT handshake check on WSS /ws/tracking."}
            ],
            review_summary="Rejected due to critical WebSocket authentication gap.",
        )

    req = await RequirementsAnalystAgent().run(
        user_input="Build a live delivery tracker for 100k users.", is_mock=True
    )
    sys_arch = await SystemArchitectAgent().run(requirements=req, is_mock=True)
    db_design = await DatabaseInfraArchitectAgent().run(requirements=req, is_mock=True)

    reviewer = ArchitectureReviewerAgent(llm=FakeChatModel(handler))
    review = await reviewer.run(
        requirements=req,
        system_architecture=sys_arch,
        database_infra_design=db_design,
        is_mock=False,
    )
    assert isinstance(review, ArchitectureReview)
    assert review.approval_status == "rejected"
    assert "system_architect" in review.revision_instructions


@pytest.mark.asyncio
async def test_missing_api_key_raises_error():
    """Calling real LLM mode without GOOGLE_API_KEY raises MissingAPIKeyError."""
    settings = Settings(GOOGLE_API_KEY="", ARCHWISE_MOCK_MODE=False, _env_file=None)
    agent = RequirementsAnalystAgent(settings=settings)

    with pytest.raises(MissingAPIKeyError):
        await agent.run(user_input="Build a SaaS analytics platform.", is_mock=False)


@pytest.mark.asyncio
async def test_malformed_response_retries_and_recovers():
    """Structured invocation retries malformed/None responses and recovers on a valid attempt."""

    def flaky_handler(schema, messages, call_num):
        if call_num == 1:
            return None  # Malformed/empty response on first attempt
        return schema(
            project_name="Recovered Project",
            project_description="Recovered after retry.",
            functional_requirements=["User login"],
            non_functional_requirements=["99.9% uptime"],
            user_roles=["User"],
            expected_scale="10,000 users",
            constraints=[],
            assumptions=[],
            open_questions=[],
            needs_clarification=False,
        )

    settings = Settings(LLM_MAX_RETRIES=2, _env_file=None)
    agent = RequirementsAnalystAgent(llm=FakeChatModel(flaky_handler), settings=settings)
    spec = await agent.run(user_input="Build a CRM portal for 10,000 users.", is_mock=False)
    assert spec.project_name == "Recovered Project"


@pytest.mark.asyncio
async def test_malformed_response_exhausts_retries():
    """Structured invocation raises AgentExecutionError after exhausting retries."""

    def always_bad_handler(schema, messages, call_num):
        raise ValueError("Invalid JSON from model")

    settings = Settings(LLM_MAX_RETRIES=2, _env_file=None)
    agent = RequirementsAnalystAgent(llm=FakeChatModel(always_bad_handler), settings=settings)

    with pytest.raises(AgentExecutionError):
        await agent.run(user_input="Build a CRM portal.", is_mock=False)


@pytest.mark.asyncio
async def test_transient_503_rotates_fallback_models_without_validation_prompt(monkeypatch):
    """Transient 503 UNAVAILABLE errors rotate fallback models and do not inject schema correction text."""
    seen_models: list[str] = []
    seen_prompts: list[str] = []

    def fake_build_gemini_llm(settings=None, model_override=None):
        chosen = model_override or settings.gemini_model
        seen_models.append(chosen)

        def handler(schema, messages, call_num):
            seen_prompts.append(str(messages[-1].content))
            if chosen == "gemini-3.5-flash-lite":
                raise RuntimeError("503 UNAVAILABLE. This model is currently experiencing high demand.")
            return schema(
                project_name="Fallback Telemetry",
                project_description="Succeeded on fallback model.",
                functional_requirements=["Ingest telemetry metrics"],
                non_functional_requirements=["99.95% availability"],
                user_roles=["SRE"],
                expected_scale="50k events/sec",
                constraints=[],
                assumptions=[],
                open_questions=[],
                needs_clarification=False,
            )

        return FakeChatModel(handler)

    monkeypatch.setattr("app.agents.base.build_gemini_llm", fake_build_gemini_llm)
    settings = Settings(
        GOOGLE_API_KEY="test-key",
        GEMINI_MODEL="gemini-3.5-flash-lite",
        LLM_MAX_RETRIES=2,
        ARCHWISE_MOCK_MODE=False,
        _env_file=None,
    )
    agent = RequirementsAnalystAgent(settings=settings)
    spec = await agent.run(user_input="Build a metrics telemetry platform.", is_mock=False)

    assert spec.project_name == "Fallback Telemetry"
    assert seen_models == ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
    assert all("IMPORTANT CORRECTION" not in p for p in seen_prompts)


def test_format_user_facing_error_cleans_raw_gemini_503():
    """Raw 503 dict dumps are converted into crisp human-readable error messages."""
    raw = RuntimeError(
        "DatabaseInfraArchitectAgent failed after 3 attempts: 503 UNAVAILABLE. "
        "{'error': {'code': 503, 'message': 'This model is currently experiencing high demand.', 'status': 'UNAVAILABLE'}}"
    )
    cleaned = format_user_facing_error(raw, agent_label="Database & Infrastructure Architect")
    assert "Database & Infrastructure Architect could not complete:" in cleaned
    assert "HTTP 503" in cleaned
    assert "{'error':" not in cleaned
    assert "failed after 3 attempts" not in cleaned
