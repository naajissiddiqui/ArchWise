"""FastAPI API routes for ArchWise users, projects, and LangGraph workflows."""

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config.settings import Settings, get_settings
from app.schemas.api import (
    AuthTokenResponse,
    GenerateArchitectureRequest,
    HealthResponse,
    LoginRequest,
    ProjectCreateRequest,
    ProjectResponse,
    RegisterRequest,
    ReportResponse,
    ResumeWorkflowRequest,
    UserResponse,
    WorkflowStatusResponse,
)
from app.services.auth import InvalidTokenError, create_access_token, decode_access_token
from app.services.project_service import ProjectService, UserAlreadyExistsError

router = APIRouter()
bearer_scheme = HTTPBearer(auto_error=False)


def get_project_service(request: Request) -> ProjectService:
    """Resolve the application-scoped ProjectService instance."""
    return request.app.state.project_service


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    """Validate the Bearer JWT and return the authenticated user record."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in with your ArchWise account.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = decode_access_token(credentials.credentials, settings=settings)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    service = get_project_service(request)
    user = await service.get_user_by_id(str(claims["sub"]))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer valid. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.get("/health", response_model=HealthResponse, tags=["System"])
@router.get("/api/health", response_model=HealthResponse, tags=["System"])
async def health_check(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Return service health, Gemini readiness, and Neon PostgreSQL connection status."""
    service: ProjectService = request.app.state.project_service
    db_configured = settings.has_database_url
    db_connected = await service.db_manager.health_check() if db_configured else False
    overall = "ok" if (not db_configured or db_connected) else "degraded"

    return HealthResponse(
        status=overall,
        app_name=settings.app_name,
        gemini_model=settings.gemini_model,
        has_api_key=settings.has_api_key,
        database_configured=db_configured,
        database_connected=db_connected,
        mock_mode_default=settings.mock_mode,
    )


@router.post(
    "/api/auth/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Auth"],
)
async def register_account(
    payload: RegisterRequest,
    service: ProjectService = Depends(get_project_service),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Register a new ArchWise user account and issue a signed JWT access token."""
    try:
        user = await service.register_user(payload)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    token, expires_in = create_access_token(
        user_id=user.user_id,
        email=user.email,
        role=user.role,
        settings=settings,
    )
    return AuthTokenResponse(access_token=token, expires_in=expires_in, user=user)


@router.post(
    "/api/auth/login",
    response_model=AuthTokenResponse,
    tags=["Auth"],
)
async def login_account(
    payload: LoginRequest,
    service: ProjectService = Depends(get_project_service),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Authenticate an ArchWise user via email/password and issue a signed JWT."""
    user = await service.authenticate_user(payload.email, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token, expires_in = create_access_token(
        user_id=user.user_id,
        email=user.email,
        role=user.role,
        settings=settings,
    )
    return AuthTokenResponse(access_token=token, expires_in=expires_in, user=user)


@router.get("/api/auth/me", response_model=UserResponse, tags=["Auth"])
async def get_authenticated_me(
    current_user: UserResponse = Depends(get_current_user),
) -> UserResponse:
    """Return the currently authenticated user profile."""
    return current_user


@router.post(
    "/api/projects",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Projects"],
)
async def create_project(
    payload: ProjectCreateRequest,
    current_user: UserResponse = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> ProjectResponse:
    """Create a new architecture design project owned by the authenticated user."""
    scoped_payload = payload.model_copy(update={"user_id": current_user.user_id})
    return await service.create_project(scoped_payload)


@router.get("/api/projects", response_model=list[ProjectResponse], tags=["Projects"])
async def list_projects(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: UserResponse = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> list[ProjectResponse]:
    """List saved architecture projects owned by the authenticated user."""
    return await service.list_projects(limit=limit, user_id=current_user.user_id)


@router.get("/api/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
async def get_project(
    project_id: str,
    current_user: UserResponse = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> ProjectResponse:
    """Retrieve a single project owned by the authenticated user."""
    project = await service.get_project(project_id, user_id=current_user.user_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' not found.",
        )
    return project


@router.get("/api/runs", response_model=list[dict[str, Any]], tags=["Architecture"])
async def list_recent_runs(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: UserResponse = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> list[dict[str, Any]]:
    """List recent workflow executions owned by the authenticated user."""
    return await service.list_recent_runs(limit=limit, user_id=current_user.user_id)


@router.post(
    "/api/architecture/generate",
    response_model=WorkflowStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["Architecture"],
)
async def generate_architecture(
    payload: GenerateArchitectureRequest,
    wait: bool = Query(
        default=False,
        description="If true, wait until the workflow finishes or pauses for clarification.",
    ),
    current_user: UserResponse = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> WorkflowStatusResponse:
    """Start the multi-agent LangGraph architecture generation workflow."""
    if payload.project_id:
        project = await service.get_project(payload.project_id, user_id=current_user.user_id)
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project '{payload.project_id}' not found.",
            )

    settings = service.settings
    effective_mock = settings.mock_mode if payload.use_mock is None else payload.use_mock
    if not effective_mock and not settings.has_api_key and service.nodes is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "GOOGLE_API_KEY is not configured. Add GOOGLE_API_KEY to .env "
                "or enable mock mode (use_mock=true / ARCHWISE_MOCK_MODE=true) for offline testing."
            ),
        )

    scoped_payload = payload.model_copy(update={"user_id": current_user.user_id})
    run_inline = wait or settings.is_serverless
    return await service.start_workflow(scoped_payload, run_in_background=not run_inline)


@router.get(
    "/api/architecture/{thread_id}",
    response_model=WorkflowStatusResponse,
    tags=["Architecture"],
)
async def get_architecture_status(
    thread_id: str,
    current_user: UserResponse = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> WorkflowStatusResponse:
    """Retrieve workflow execution status, agent progress, and generated architecture artifacts."""
    result = await service.get_workflow_status(thread_id, user_id=current_user.user_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow thread '{thread_id}' not found.",
        )
    return result


@router.get(
    "/api/architecture/{thread_id}/report",
    response_model=ReportResponse,
    tags=["Architecture"],
)
async def get_architecture_report(
    thread_id: str,
    current_user: UserResponse = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> ReportResponse:
    """Retrieve the final Markdown architecture report and Mermaid diagrams."""
    wf_status = await service.get_workflow_status(thread_id, user_id=current_user.user_id)
    if wf_status is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow thread '{thread_id}' not found.",
        )
    report = await service.get_report(thread_id, user_id=current_user.user_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Report not yet available for thread '{thread_id}' "
                f"(current status: {wf_status.execution_status})."
            ),
        )
    return report


@router.post(
    "/api/architecture/{thread_id}/resume",
    response_model=WorkflowStatusResponse,
    tags=["Architecture"],
)
async def resume_architecture_workflow(
    thread_id: str,
    payload: ResumeWorkflowRequest,
    wait: bool = Query(
        default=False,
        description="If true, wait until the resumed workflow finishes or pauses again.",
    ),
    current_user: UserResponse = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> WorkflowStatusResponse:
    """Resume a paused LangGraph workflow from its Neon PostgreSQL checkpoint."""
    current = await service.get_workflow_status(thread_id, user_id=current_user.user_id)
    if current is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow thread '{thread_id}' not found.",
        )

    if not current.needs_clarification and current.execution_status != "awaiting_clarification":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Workflow thread '{thread_id}' is not paused for clarification "
                f"(current status: {current.execution_status})."
            ),
        )

    if not (payload.clarification_answers or payload.additional_notes or payload.approved is not None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide clarification_answers, approved, or additional_notes to resume.",
        )

    run_inline = wait or service.settings.is_serverless
    resumed = await service.resume_workflow(
        thread_id=thread_id,
        payload=payload,
        run_in_background=not run_inline,
        user_id=current_user.user_id,
    )
    assert resumed is not None
    return resumed
