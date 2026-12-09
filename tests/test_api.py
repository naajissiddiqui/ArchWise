"""FastAPI endpoint tests using mocked PostgreSQL/LangGraph persistence."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi.testclient import TestClient
import pytest

from app.config.settings import Settings
from app.main import create_app
from app.schemas.api import (
    GenerateArchitectureRequest,
    ProjectCreateRequest,
    ProjectResponse,
    RegisterRequest,
    ReportResponse,
    ResumeWorkflowRequest,
    UserResponse,
    WorkflowStatusResponse,
)
from app.services.auth import hash_password, verify_password
from app.services.project_service import UserAlreadyExistsError
from app.agents.mock_responses import (
    mock_architecture_review,
    mock_database_infra_design,
    mock_requirements_analysis,
    mock_system_architecture,
)


class _StubDBManager:
    def __init__(self, connected: bool = True):
        self.connected = connected

    async def open(self):
        return None

    async def close(self):
        return None

    async def health_check(self):
        return self.connected


class _StubProjectService:
    """In-memory stub of ProjectService implementing the exact async service contract."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.db_manager = _StubDBManager(connected=True)
        self.nodes = None
        self._active_tasks = {}
        self.users: dict[str, UserResponse] = {}
        self.password_hashes: dict[str, str] = {}
        self.projects: dict[str, ProjectResponse] = {}
        self.workflows: dict[str, WorkflowStatusResponse] = {}

        now = datetime.now(timezone.utc)
        seed_user = UserResponse(
            user_id="00000000-0000-0000-0000-000000000101",
            email=settings.default_admin_email.lower(),
            full_name=settings.default_admin_name,
            role="owner",
            created_at=now,
            updated_at=now,
        )
        self.users[seed_user.user_id] = seed_user
        self.password_hashes[seed_user.email] = hash_password(settings.default_admin_password)

    async def initialize(self):
        return None

    async def shutdown(self):
        return None

    async def register_user(self, payload: RegisterRequest) -> UserResponse:
        email = payload.email.strip().lower()
        if any(u.email == email for u in self.users.values()) and email in self.password_hashes:
            raise UserAlreadyExistsError(f"An account for '{email}' already exists.")
        now = datetime.now(timezone.utc)
        user = UserResponse(
            user_id=str(uuid.uuid4()),
            email=email,
            full_name=payload.full_name.strip(),
            role="architect",
            created_at=now,
            updated_at=now,
        )
        self.users[user.user_id] = user
        self.password_hashes[email] = hash_password(payload.password)
        return user

    async def authenticate_user(self, email: str, password: str) -> Optional[UserResponse]:
        normalized = email.strip().lower()
        user = next((u for u in self.users.values() if u.email == normalized), None)
        if not user:
            return None
        if not verify_password(password, self.password_hashes.get(normalized)):
            return None
        return user

    async def get_user_by_id(self, user_id: str) -> Optional[UserResponse]:
        return self.users.get(user_id)

    async def create_project(self, payload: ProjectCreateRequest) -> ProjectResponse:
        now = datetime.now(timezone.utc)
        proj = ProjectResponse(
            project_id=str(uuid.uuid4()),
            user_id=payload.user_id,
            project_name=payload.project_name,
            description=payload.description,
            expected_scale=payload.expected_scale,
            constraints=payload.constraints,
            preferred_technologies=payload.preferred_technologies,
            latest_thread_id=None,
            latest_status="created",
            created_at=now,
            updated_at=now,
        )
        self.projects[proj.project_id] = proj
        return proj

    async def list_projects(self, limit: int = 50, user_id: Optional[str] = None):
        items = list(self.projects.values())
        if user_id is not None:
            items = [p for p in items if p.user_id == user_id]
        return items[:limit]

    async def get_project(
        self, project_id: str, user_id: Optional[str] = None
    ) -> Optional[ProjectResponse]:
        proj = self.projects.get(project_id)
        if proj is None:
            return None
        if user_id is not None and proj.user_id != user_id:
            return None
        return proj

    async def list_recent_runs(self, limit: int = 20, user_id: Optional[str] = None):
        runs = list(self.workflows.values())
        if user_id is not None:
            runs = [wf for wf in runs if wf.user_id == user_id]
        return [
            {
                "thread_id": wf.thread_id,
                "project_id": wf.project_id,
                "user_id": wf.user_id,
                "status": wf.execution_status,
                "is_mock": wf.is_mock,
            }
            for wf in runs
        ][:limit]

    async def start_workflow(
        self, payload: GenerateArchitectureRequest, *, run_in_background: bool = True
    ) -> WorkflowStatusResponse:
        thread_id = str(uuid.uuid4())
        is_mock = bool(payload.use_mock)
        req = mock_requirements_analysis(
            user_input=payload.requirements,
            project_name_hint=payload.project_name,
            expected_scale_hint=payload.expected_scale,
            constraints_hint=payload.constraints,
            preferred_tech_hint=payload.preferred_technologies,
        )

        if req.needs_clarification:
            wf = WorkflowStatusResponse(
                thread_id=thread_id,
                project_id=payload.project_id,
                user_id=payload.user_id,
                execution_status="awaiting_clarification",
                is_mock=is_mock,
                needs_clarification=True,
                open_questions=req.open_questions,
                clarification_reason=req.clarification_reason,
                requirements_spec=req,
                agent_statuses={"requirements_analyst": "completed"},
            )
        else:
            sys_arch = mock_system_architecture(req)
            db_design = mock_database_infra_design(req)
            review = mock_architecture_review(req, sys_arch, db_design)
            wf = WorkflowStatusResponse(
                thread_id=thread_id,
                project_id=payload.project_id,
                user_id=payload.user_id,
                execution_status="completed",
                is_mock=is_mock,
                requirements_spec=req,
                system_architecture=sys_arch,
                database_infra_design=db_design,
                reviewer_feedback=review,
                final_report=f"# Technical Architecture Report — {req.project_name}\n",
                agent_statuses={
                    "requirements_analyst": "completed",
                    "system_architect": "completed",
                    "database_architect": "completed",
                    "architecture_reviewer": "completed",
                },
            )

        self.workflows[thread_id] = wf
        return wf

    async def get_workflow_status(
        self, thread_id: str, user_id: Optional[str] = None
    ) -> Optional[WorkflowStatusResponse]:
        wf = self.workflows.get(thread_id)
        if wf is None:
            return None
        if user_id is not None and wf.user_id != user_id:
            return None
        return wf

    async def get_report(
        self, thread_id: str, user_id: Optional[str] = None
    ) -> Optional[ReportResponse]:
        wf = await self.get_workflow_status(thread_id, user_id=user_id)
        if not wf or not wf.final_report:
            return None
        return ReportResponse(
            thread_id=thread_id,
            project_id=wf.project_id,
            project_name=wf.requirements_spec.project_name if wf.requirements_spec else "ArchWise",
            execution_status=wf.execution_status,
            is_mock=wf.is_mock,
            report_markdown=wf.final_report,
            system_diagram_mermaid=wf.system_architecture.architecture_diagram,
            er_diagram_mermaid=wf.database_infra_design.entity_relationship_diagram,
            generated_at=datetime.now(timezone.utc),
        )

    async def resume_workflow(
        self,
        thread_id: str,
        payload: ResumeWorkflowRequest,
        *,
        run_in_background: bool = True,
        user_id: Optional[str] = None,
    ) -> Optional[WorkflowStatusResponse]:
        wf = await self.get_workflow_status(thread_id, user_id=user_id)
        if not wf:
            return None
        req = mock_requirements_analysis(
            user_input=wf.requirements_spec.project_description if wf.requirements_spec else "App",
            clarification_answers=payload.clarification_answers,
        )
        sys_arch = mock_system_architecture(req)
        db_design = mock_database_infra_design(req)
        review = mock_architecture_review(req, sys_arch, db_design)
        updated = WorkflowStatusResponse(
            thread_id=thread_id,
            project_id=wf.project_id,
            user_id=wf.user_id,
            execution_status="completed",
            is_mock=wf.is_mock,
            needs_clarification=False,
            requirements_spec=req,
            system_architecture=sys_arch,
            database_infra_design=db_design,
            reviewer_feedback=review,
            final_report=f"# Technical Architecture Report — {req.project_name}\n",
            agent_statuses={
                "requirements_analyst": "completed",
                "system_architect": "completed",
                "database_architect": "completed",
                "architecture_reviewer": "completed",
            },
        )
        self.workflows[thread_id] = updated
        return updated


def _build_test_client(*, has_api_key: bool = False) -> TestClient:
    settings = Settings(
        GOOGLE_API_KEY="fake-test-key" if has_api_key else "",
        DATABASE_URL="postgresql://user:pass@ep-test.neon.tech/archwise?sslmode=require",
        ARCHWISE_MOCK_MODE=False,
        _env_file=None,
    )
    stub_service = _StubProjectService(settings=settings)
    app = create_app(settings=settings, project_service=stub_service)
    return TestClient(app)


def _auth_headers(client: TestClient, email: str = "naajis@gmail.com", password: str = "Naajis@123") -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_user_project_lifecycle():
    """Verify /health, JWT auth login, /api/auth/me, and /api/projects endpoints."""
    with _build_test_client() as client:
        health = client.get("/health")
        assert health.status_code == 200
        body = health.json()
        assert body["database_configured"] is True
        assert body["database_connected"] is True

        # Protected endpoints reject missing bearer token
        assert client.get("/api/projects").status_code == 401

        headers = _auth_headers(client)
        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["email"] == "naajis@gmail.com"
        user_id = me.json()["user_id"]

        proj_resp = client.post(
            "/api/projects",
            json={
                "project_name": "Swiggy Clone",
                "description": "Food delivery platform supporting 100k users and live tracking.",
                "user_id": user_id,
            },
            headers=headers,
        )
        assert proj_resp.status_code == 201
        project_id = proj_resp.json()["project_id"]

        fetched = client.get(f"/api/projects/{project_id}", headers=headers)
        assert fetched.status_code == 200
        assert fetched.json()["project_name"] == "Swiggy Clone"


def test_generate_architecture_missing_api_key_rejected():
    """Calling generate with use_mock=False and no GOOGLE_API_KEY returns HTTP 400."""
    with _build_test_client(has_api_key=False) as client:
        headers = _auth_headers(client)
        resp = client.post(
            "/api/architecture/generate",
            json={
                "requirements": "Build a food delivery platform supporting 100,000 users.",
                "use_mock": False,
            },
            headers=headers,
        )
        assert resp.status_code == 400
        assert "GOOGLE_API_KEY" in resp.json()["detail"]


def test_generate_status_and_report_endpoints():
    """Verify /api/architecture/generate, /{thread_id}, and /{thread_id}/report."""
    with _build_test_client() as client:
        headers = _auth_headers(client)
        gen = client.post(
            "/api/architecture/generate?wait=true",
            json={
                "project_name": "QuickBite",
                "requirements": (
                    "Build a food delivery platform similar to Swiggy supporting 100,000 users, "
                    "real-time order tracking, restaurant management, payments, and notifications."
                ),
                "use_mock": True,
            },
            headers=headers,
        )
        assert gen.status_code == 202
        thread_id = gen.json()["thread_id"]

        status_resp = client.get(f"/api/architecture/{thread_id}", headers=headers)
        assert status_resp.status_code == 200
        assert status_resp.json()["execution_status"] == "completed"

        report_resp = client.get(f"/api/architecture/{thread_id}/report", headers=headers)
        assert report_resp.status_code == 200
        rep = report_resp.json()
        assert "Technical Architecture Report" in rep["report_markdown"]
        assert "flowchart TD" in rep["system_diagram_mermaid"]
        assert "erDiagram" in rep["er_diagram_mermaid"]


def test_clarification_pause_and_resume_endpoint():
    """Verify 409 before completion and successful POST /resume after clarification."""
    with _build_test_client() as client:
        headers = _auth_headers(client)
        gen = client.post(
            "/api/architecture/generate?wait=true",
            json={"requirements": "Build an app", "use_mock": True},
            headers=headers,
        )
        assert gen.status_code == 202
        thread_id = gen.json()["thread_id"]
        assert gen.json()["execution_status"] == "awaiting_clarification"

        # Report not ready yet -> 409
        premature = client.get(f"/api/architecture/{thread_id}/report", headers=headers)
        assert premature.status_code == 409

        # Resume with clarification answers -> completes
        resumed = client.post(
            f"/api/architecture/{thread_id}/resume?wait=true",
            json={"clarification_answers": "Ride-sharing app for 100k riders with live GPS tracking."},
            headers=headers,
        )
        assert resumed.status_code == 200
        assert resumed.json()["execution_status"] == "completed"

        report_resp = client.get(f"/api/architecture/{thread_id}/report", headers=headers)
        assert report_resp.status_code == 200


def test_not_found_errors():
    """Unknown project or thread IDs return HTTP 404."""
    with _build_test_client() as client:
        headers = _auth_headers(client)
        assert client.get("/api/projects/non-existent", headers=headers).status_code == 404
        assert client.get("/api/architecture/non-existent", headers=headers).status_code == 404
        assert client.get("/api/architecture/non-existent/report", headers=headers).status_code == 404


def test_jwt_auth_isolation_between_users():
    """Verify separate user accounts cannot read each other's projects or workflow reports."""
    with _build_test_client() as client:
        owner_headers = _auth_headers(client, "naajis@gmail.com", "Naajis@123")
        created = client.post(
            "/api/projects",
            json={
                "project_name": "Owner Private App",
                "description": "Private architecture owned exclusively by naajis@gmail.com.",
            },
            headers=owner_headers,
        )
        assert created.status_code == 201
        project_id = created.json()["project_id"]

        reg = client.post(
            "/api/auth/register",
            json={
                "email": "second@archwise.io",
                "full_name": "Second Architect",
                "password": "Password123!",
            },
        )
        assert reg.status_code == 201
        other_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Second user sees empty project list and 404 on owner's project
        assert client.get("/api/projects", headers=other_headers).json() == []
        assert client.get(f"/api/projects/{project_id}", headers=other_headers).status_code == 404

        # Bad password fails with 401
        bad = client.post(
            "/api/auth/login",
            json={"email": "naajis@gmail.com", "password": "wrong-password"},
        )
        assert bad.status_code == 401


def test_vercel_serverless_runs_workflow_inline():
    """When VERCEL is enabled, workflow generate/resume run inline without detached background tasks."""
    settings = Settings(
        GOOGLE_API_KEY="",
        DATABASE_URL="postgresql://user:pass@ep-test.neon.tech/archwise?sslmode=require",
        ARCHWISE_MOCK_MODE=True,
        VERCEL=True,
        _env_file=None,
    )
    stub = _StubProjectService(settings=settings)
    seen_bg_flags: list[bool] = []
    orig_start = stub.start_workflow

    async def tracked_start(payload, *, run_in_background: bool = True):
        seen_bg_flags.append(run_in_background)
        return await orig_start(payload, run_in_background=run_in_background)

    stub.start_workflow = tracked_start  # type: ignore[method-assign]
    app = create_app(settings=settings, project_service=stub)

    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        headers = _auth_headers(client)
        gen = client.post(
            "/api/architecture/generate",
            json={
                "project_name": "Serverless Check",
                "requirements": "Build a multi-tenant telemetry SaaS supporting 100k concurrent streams.",
                "use_mock": True,
            },
            headers=headers,
        )
        assert gen.status_code == 202
        assert seen_bg_flags == [False]
