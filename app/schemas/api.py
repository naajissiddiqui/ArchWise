"""Pydantic schemas for FastAPI request and response models."""

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.architecture import DatabaseInfraDesign, SystemArchitecture
from app.schemas.requirements import RequirementsSpec
from app.schemas.review import ArchitectureReview


class RegisterRequest(BaseModel):
    """Payload to register a new authenticated ArchWise user."""

    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    """Payload to authenticate an existing ArchWise user with email and password."""

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Persisted user profile returned by the API."""

    user_id: str
    email: str
    full_name: str
    role: str
    created_at: datetime
    updated_at: datetime


class AuthTokenResponse(BaseModel):
    """Signed JWT bearer token payload returned after login or registration."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class ProjectCreateRequest(BaseModel):
    """Payload to create a new architecture project."""

    project_name: str = Field(..., min_length=2, max_length=150)
    description: str = Field(..., min_length=10, max_length=10000)
    user_id: Optional[str] = Field(default=None)
    expected_scale: Optional[str] = Field(default=None, max_length=1000)
    constraints: Optional[str] = Field(default=None, max_length=2000)
    preferred_technologies: Optional[str] = Field(default=None, max_length=1000)


class ProjectResponse(BaseModel):
    """Persisted project summary returned by the API."""

    project_id: str
    user_id: Optional[str] = None
    project_name: str
    description: str
    expected_scale: Optional[str] = None
    constraints: Optional[str] = None
    preferred_technologies: Optional[str] = None
    latest_thread_id: Optional[str] = None
    latest_status: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class GenerateArchitectureRequest(BaseModel):
    """Payload to start an architecture generation workflow."""

    project_id: Optional[str] = None
    user_id: Optional[str] = None
    project_name: Optional[str] = Field(default=None, max_length=150)
    requirements: str = Field(..., min_length=3, max_length=10000)
    expected_scale: Optional[str] = Field(default=None, max_length=1000)
    constraints: Optional[str] = Field(default=None, max_length=2000)
    preferred_technologies: Optional[str] = Field(default=None, max_length=1000)
    use_mock: Optional[bool] = Field(
        default=None,
        description="Optional override to run deterministic mock mode for testing without Gemini API calls.",
    )


class ResumeWorkflowRequest(BaseModel):
    """Payload to resume an interrupted workflow after user clarification or approval."""

    clarification_answers: Optional[str] = Field(
        default=None,
        description="User answers to the Requirements Analyst's open questions.",
    )
    approved: Optional[bool] = Field(
        default=None,
        description="Optional approval flag if resuming from an approval checkpoint.",
    )
    additional_notes: Optional[str] = Field(default=None)


class WorkflowStatusResponse(BaseModel):
    """Current workflow state, agent statuses, and generated artifacts for a thread."""

    thread_id: str
    project_id: Optional[str] = None
    user_id: Optional[str] = None
    execution_status: str
    is_mock: bool = False
    revision_count: int = 0
    max_revisions: int = 3
    agent_statuses: dict[str, str] = Field(default_factory=dict)
    execution_log: list[str] = Field(default_factory=list)
    needs_clarification: bool = False
    open_questions: list[str] = Field(default_factory=list)
    clarification_reason: Optional[str] = None
    requirements_spec: Optional[RequirementsSpec] = None
    system_architecture: Optional[SystemArchitecture] = None
    database_infra_design: Optional[DatabaseInfraDesign] = None
    reviewer_feedback: Optional[ArchitectureReview] = None
    final_report: Optional[str] = None
    error: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReportResponse(BaseModel):
    """Final Markdown architecture report response."""

    thread_id: str
    project_id: Optional[str] = None
    project_name: str
    execution_status: str
    is_mock: bool = False
    report_markdown: str
    system_diagram_mermaid: Optional[str] = None
    er_diagram_mermaid: Optional[str] = None
    generated_at: datetime


class HealthResponse(BaseModel):
    """Service health response."""

    status: Literal["ok", "degraded"] = "ok"
    app_name: str
    gemini_model: str
    has_api_key: bool
    database_configured: bool
    database_connected: bool
    mock_mode_default: bool
