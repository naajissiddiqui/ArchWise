"""Neon PostgreSQL persistence and LangGraph workflow lifecycle service."""

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from langgraph.types import Command
from psycopg.types.json import Jsonb

from app.agents.base import format_user_facing_error
from app.config.settings import Settings, get_settings
from app.db.connection import DatabaseManager
from app.db.migrations import run_migrations
from app.graph.nodes import WorkflowNodes
from app.graph.workflow import compile_postgres_workflow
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
from app.schemas.architecture import DatabaseInfraDesign, SystemArchitecture
from app.schemas.requirements import RequirementsSpec
from app.schemas.review import ArchitectureReview

logger = logging.getLogger(__name__)


class UserAlreadyExistsError(ValueError):
    """Raised when registering an email address that already has an active password."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _coerce_model(value: Any, model_cls: Any) -> Any:
    """Safely coerce dict or Pydantic instance loaded from PostgreSQL checkpoint."""
    if value is None:
        return None
    if isinstance(value, model_cls):
        return value
    if isinstance(value, dict):
        return model_cls.model_validate(value)
    return value


class ProjectService:
    """Manages Neon PostgreSQL persistence and LangGraph workflow execution/recovery."""

    def __init__(
        self,
        *,
        db_manager: Optional[DatabaseManager] = None,
        settings: Optional[Settings] = None,
        nodes: Optional[WorkflowNodes] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.db_manager = db_manager or DatabaseManager(settings=self.settings)
        self.nodes = nodes
        self._active_tasks: dict[str, asyncio.Task[None]] = {}
        self._initialized = False

    async def initialize(self) -> None:
        """Open the Neon connection pool and apply migrations + LangGraph checkpointer setup."""
        if self._initialized:
            return
        await self.db_manager.open()
        await run_migrations(self.db_manager)
        await self._ensure_default_user_and_backfill()
        self._initialized = True

    async def _ensure_default_user_and_backfill(self) -> None:
        """Ensure the default owner account exists and owns all pre-auth records."""
        email = self.settings.default_admin_email.strip().lower()
        password = self.settings.default_admin_password
        full_name = self.settings.default_admin_name.strip() or "Naajis"
        if not email or not password:
            return

        user_id = str(uuid.uuid4())
        now = _utc_now()
        pwd_hash = hash_password(password)

        async with self.db_manager.connection() as conn:
            async with conn.transaction():
                async with conn.cursor() as cur:
                    await cur.execute(
                        """
                        INSERT INTO users (
                            user_id, email, full_name, role, password_hash, created_at, updated_at
                        )
                        VALUES (%s, %s, %s, 'owner', %s, %s, %s)
                        ON CONFLICT (email) DO UPDATE
                        SET password_hash = COALESCE(users.password_hash, EXCLUDED.password_hash),
                            updated_at = EXCLUDED.updated_at
                        RETURNING user_id::text AS user_id
                        """,
                        (user_id, email, full_name, pwd_hash, now, now),
                    )
                    row = await cur.fetchone()
                    if row and row.get("user_id"):
                        owner_id = row["user_id"]
                        await cur.execute(
                            "UPDATE projects SET user_id = %s WHERE user_id IS NULL",
                            (owner_id,),
                        )
                        await cur.execute(
                            "UPDATE workflow_runs SET user_id = %s WHERE user_id IS NULL",
                            (owner_id,),
                        )

    async def shutdown(self) -> None:
        """Cancel active tasks and close the Neon PostgreSQL pool."""
        for task in list(self._active_tasks.values()):
            task.cancel()
        await self.db_manager.close()
        self._initialized = False

    async def _ensure_init(self) -> None:
        if not self._initialized:
            await self.initialize()

    async def register_user(self, payload: RegisterRequest) -> UserResponse:
        """Register a new authenticated user with a salted password hash."""
        await self._ensure_init()
        email = payload.email.strip().lower()
        full_name = payload.full_name.strip()
        pwd_hash = hash_password(payload.password)
        now = _utc_now()

        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT user_id::text, password_hash
                    FROM users
                    WHERE LOWER(email) = %s
                    """,
                    (email,),
                )
                existing = await cur.fetchone()
                if existing is not None:
                    if existing.get("password_hash"):
                        raise UserAlreadyExistsError(
                            f"An account for '{email}' already exists."
                        )
                    await cur.execute(
                        """
                        UPDATE users
                        SET full_name = %s, password_hash = %s, updated_at = %s
                        WHERE user_id = %s
                        RETURNING user_id::text, email, full_name, role, created_at, updated_at
                        """,
                        (full_name, pwd_hash, now, existing["user_id"]),
                    )
                    updated = await cur.fetchone()
                    assert updated is not None
                    return UserResponse(**updated)

                user_id = str(uuid.uuid4())
                await cur.execute(
                    """
                    INSERT INTO users (
                        user_id, email, full_name, role, password_hash, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, 'architect', %s, %s, %s)
                    RETURNING user_id::text, email, full_name, role, created_at, updated_at
                    """,
                    (user_id, email, full_name, pwd_hash, now, now),
                )
                row = await cur.fetchone()
        assert row is not None
        return UserResponse(**row)

    async def authenticate_user(self, email: str, password: str) -> Optional[UserResponse]:
        """Validate email and password credentials and return the user profile on success."""
        await self._ensure_init()
        normalized = email.strip().lower()
        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT user_id::text, email, full_name, role, password_hash, created_at, updated_at
                    FROM users
                    WHERE LOWER(email) = %s
                    """,
                    (normalized,),
                )
                row = await cur.fetchone()

        if row is None or not verify_password(password, row.get("password_hash")):
            return None

        return UserResponse(
            user_id=row["user_id"],
            email=row["email"],
            full_name=row["full_name"],
            role=row["role"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    async def get_user_by_id(self, user_id: str) -> Optional[UserResponse]:
        """Retrieve a user profile by UUID."""
        await self._ensure_init()
        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT user_id::text, email, full_name, role, created_at, updated_at
                    FROM users
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )
                row = await cur.fetchone()
        return UserResponse(**row) if row else None

    async def create_project(self, payload: ProjectCreateRequest) -> ProjectResponse:
        """Persist a new architecture project in Neon PostgreSQL."""
        await self._ensure_init()
        project_id = str(uuid.uuid4())
        now = _utc_now()

        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO projects (
                        project_id, user_id, project_name, description, expected_scale,
                        constraints, preferred_technologies, latest_thread_id,
                        latest_status, created_at, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, 'created', %s, %s)
                    RETURNING project_id::text, user_id::text, project_name, description,
                              expected_scale, constraints, preferred_technologies,
                              latest_thread_id, latest_status, created_at, updated_at
                    """,
                    (
                        project_id,
                        payload.user_id,
                        payload.project_name,
                        payload.description,
                        payload.expected_scale,
                        payload.constraints,
                        payload.preferred_technologies,
                        now,
                        now,
                    ),
                )
                row = await cur.fetchone()

        assert row is not None
        return ProjectResponse(**row)

    async def list_projects(
        self, limit: int = 50, user_id: Optional[str] = None
    ) -> list[ProjectResponse]:
        """Return recent projects ordered by updated_at descending."""
        await self._ensure_init()
        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                if user_id is not None:
                    await cur.execute(
                        """
                        SELECT project_id::text, user_id::text, project_name, description,
                               expected_scale, constraints, preferred_technologies,
                               latest_thread_id, latest_status, created_at, updated_at
                        FROM projects
                        WHERE user_id = %s
                        ORDER BY updated_at DESC
                        LIMIT %s
                        """,
                        (user_id, limit),
                    )
                else:
                    await cur.execute(
                        """
                        SELECT project_id::text, user_id::text, project_name, description,
                               expected_scale, constraints, preferred_technologies,
                               latest_thread_id, latest_status, created_at, updated_at
                        FROM projects
                        ORDER BY updated_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                rows = await cur.fetchall()

        return [ProjectResponse(**row) for row in rows]

    async def get_project(
        self, project_id: str, user_id: Optional[str] = None
    ) -> Optional[ProjectResponse]:
        """Retrieve a single project by ID (optionally scoped to user_id)."""
        await self._ensure_init()
        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                if user_id is not None:
                    await cur.execute(
                        """
                        SELECT project_id::text, user_id::text, project_name, description,
                               expected_scale, constraints, preferred_technologies,
                               latest_thread_id, latest_status, created_at, updated_at
                        FROM projects
                        WHERE project_id = %s AND user_id = %s
                        """,
                        (project_id, user_id),
                    )
                else:
                    await cur.execute(
                        """
                        SELECT project_id::text, user_id::text, project_name, description,
                               expected_scale, constraints, preferred_technologies,
                               latest_thread_id, latest_status, created_at, updated_at
                        FROM projects
                        WHERE project_id = %s
                        """,
                        (project_id,),
                    )
                row = await cur.fetchone()

        return ProjectResponse(**row) if row else None

    async def list_recent_runs(
        self, limit: int = 20, user_id: Optional[str] = None
    ) -> list[dict[str, Any]]:
        """Return recent workflow runs joined with project names."""
        await self._ensure_init()
        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                if user_id is not None:
                    await cur.execute(
                        """
                        SELECT r.thread_id, r.project_id::text AS project_id, r.user_id::text AS user_id,
                               r.user_input, r.is_mock, r.status, r.revision_count,
                               r.created_at, r.updated_at, p.project_name
                        FROM workflow_runs r
                        LEFT JOIN projects p ON r.project_id = p.project_id
                        WHERE r.user_id = %s
                        ORDER BY r.updated_at DESC
                        LIMIT %s
                        """,
                        (user_id, limit),
                    )
                else:
                    await cur.execute(
                        """
                        SELECT r.thread_id, r.project_id::text AS project_id, r.user_id::text AS user_id,
                               r.user_input, r.is_mock, r.status, r.revision_count,
                               r.created_at, r.updated_at, p.project_name
                        FROM workflow_runs r
                        LEFT JOIN projects p ON r.project_id = p.project_id
                        ORDER BY r.updated_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                rows = await cur.fetchall()

        return [dict(row) for row in rows]

    async def _update_run_status(
        self,
        *,
        thread_id: str,
        project_id: Optional[str],
        status: str,
        revision_count: int = 0,
        error: Optional[str] = None,
    ) -> None:
        now = _utc_now()
        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE workflow_runs
                    SET status = %s, revision_count = %s, error = %s, updated_at = %s
                    WHERE thread_id = %s
                    """,
                    (status, revision_count, error, now, thread_id),
                )
                if project_id:
                    await cur.execute(
                        """
                        UPDATE projects
                        SET latest_thread_id = %s, latest_status = %s, updated_at = %s
                        WHERE project_id = %s
                        """,
                        (thread_id, status, now, project_id),
                    )

    async def _persist_domain_artifacts(
        self,
        *,
        thread_id: str,
        project_id: Optional[str],
        values: dict[str, Any],
        is_mock: bool,
    ) -> None:
        """Persist requirements, designs (with Mermaid), reviews, and reports into Neon PostgreSQL."""
        req = _coerce_model(values.get("requirements_spec"), RequirementsSpec)
        sys_arch = _coerce_model(values.get("system_architecture"), SystemArchitecture)
        db_design = _coerce_model(values.get("database_infra_design"), DatabaseInfraDesign)
        review = _coerce_model(values.get("reviewer_feedback"), ArchitectureReview)
        final_report: Optional[str] = values.get("final_report")
        revision_num = int(values.get("revision_count", 0))
        now = _utc_now()

        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                if req is not None:
                    await cur.execute(
                        """
                        INSERT INTO requirements_specs (
                            spec_id, thread_id, project_id, project_name, project_description,
                            expected_scale, needs_clarification, spec_json, created_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (thread_id) DO UPDATE
                        SET project_name = EXCLUDED.project_name,
                            project_description = EXCLUDED.project_description,
                            expected_scale = EXCLUDED.expected_scale,
                            needs_clarification = EXCLUDED.needs_clarification,
                            spec_json = EXCLUDED.spec_json
                        """,
                        (
                            str(uuid.uuid4()),
                            thread_id,
                            project_id,
                            req.project_name,
                            req.project_description,
                            req.expected_scale,
                            req.needs_clarification,
                            Jsonb(req.model_dump(mode="json")),
                            now,
                        ),
                    )

                if sys_arch is not None and db_design is not None:
                    await cur.execute(
                        """
                        INSERT INTO architecture_designs (
                            design_id, thread_id, project_id, revision_number,
                            architecture_style, system_diagram_mermaid, er_diagram_mermaid,
                            system_architecture_json, database_infra_json, created_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (thread_id, revision_number) DO UPDATE
                        SET architecture_style = EXCLUDED.architecture_style,
                            system_diagram_mermaid = EXCLUDED.system_diagram_mermaid,
                            er_diagram_mermaid = EXCLUDED.er_diagram_mermaid,
                            system_architecture_json = EXCLUDED.system_architecture_json,
                            database_infra_json = EXCLUDED.database_infra_json
                        """,
                        (
                            str(uuid.uuid4()),
                            thread_id,
                            project_id,
                            revision_num,
                            sys_arch.architecture_style,
                            sys_arch.architecture_diagram,
                            db_design.entity_relationship_diagram,
                            Jsonb(sys_arch.model_dump(mode="json")),
                            Jsonb(db_design.model_dump(mode="json")),
                            now,
                        ),
                    )

                if review is not None:
                    await cur.execute(
                        """
                        INSERT INTO architecture_reviews (
                            review_id, thread_id, project_id, revision_number,
                            approval_status, overall_score, severity, review_summary,
                            review_json, created_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (thread_id, revision_number) DO UPDATE
                        SET approval_status = EXCLUDED.approval_status,
                            overall_score = EXCLUDED.overall_score,
                            severity = EXCLUDED.severity,
                            review_summary = EXCLUDED.review_summary,
                            review_json = EXCLUDED.review_json
                        """,
                        (
                            str(uuid.uuid4()),
                            thread_id,
                            project_id,
                            revision_num,
                            review.approval_status,
                            review.overall_score,
                            review.severity,
                            review.review_summary,
                            Jsonb(review.model_dump(mode="json")),
                            now,
                        ),
                    )

                if final_report is not None:
                    project_name = req.project_name if req else "ArchWise Architecture"
                    sys_mermaid = sys_arch.architecture_diagram if sys_arch else None
                    er_mermaid = db_design.entity_relationship_diagram if db_design else None
                    await cur.execute(
                        """
                        INSERT INTO architecture_reports (
                            report_id, thread_id, project_id, project_name, report_markdown,
                            system_diagram_mermaid, er_diagram_mermaid, is_mock, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (thread_id) DO UPDATE
                        SET project_name = EXCLUDED.project_name,
                            report_markdown = EXCLUDED.report_markdown,
                            system_diagram_mermaid = EXCLUDED.system_diagram_mermaid,
                            er_diagram_mermaid = EXCLUDED.er_diagram_mermaid,
                            updated_at = EXCLUDED.updated_at
                        """,
                        (
                            str(uuid.uuid4()),
                            thread_id,
                            project_id,
                            project_name,
                            final_report,
                            sys_mermaid,
                            er_mermaid,
                            is_mock,
                            now,
                            now,
                        ),
                    )

    async def start_workflow(
        self,
        payload: GenerateArchitectureRequest,
        *,
        run_in_background: bool = True,
    ) -> WorkflowStatusResponse:
        """Create a workflow run in Neon PostgreSQL and execute the LangGraph workflow."""
        await self._ensure_init()

        project_id = payload.project_id
        if project_id is None:
            created = await self.create_project(
                ProjectCreateRequest(
                    project_name=payload.project_name or payload.requirements[:60].strip() or "Untitled Project",
                    description=payload.requirements if len(payload.requirements) >= 10 else payload.requirements.ljust(10),
                    user_id=payload.user_id,
                    expected_scale=payload.expected_scale,
                    constraints=payload.constraints,
                    preferred_technologies=payload.preferred_technologies,
                )
            )
            project_id = created.project_id

        thread_id = str(uuid.uuid4())
        is_mock = self.settings.mock_mode if payload.use_mock is None else payload.use_mock
        now = _utc_now()

        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO workflow_runs (
                        thread_id, project_id, user_id, user_input, is_mock,
                        status, revision_count, error, created_at, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, 'running', 0, NULL, %s, %s)
                    """,
                    (thread_id, project_id, payload.user_id, payload.requirements, is_mock, now, now),
                )
                await cur.execute(
                    """
                    UPDATE projects
                    SET latest_thread_id = %s, latest_status = 'running', updated_at = %s
                    WHERE project_id = %s
                    """,
                    (thread_id, now, project_id),
                )

        initial_state: dict[str, Any] = {
            "thread_id": thread_id,
            "project_id": project_id,
            "user_id": payload.user_id,
            "is_mock": is_mock,
            "user_input": payload.requirements,
            "project_name_hint": payload.project_name,
            "expected_scale_hint": payload.expected_scale,
            "constraints_hint": payload.constraints,
            "preferred_tech_hint": payload.preferred_technologies,
            "revision_count": 0,
            "max_revisions": self.settings.max_revisions,
            "execution_status": "analyzing_requirements",
            "agent_statuses": {
                "requirements_analyst": "running",
                "system_architect": "pending",
                "database_architect": "pending",
                "architecture_reviewer": "pending",
            },
            "execution_log": ["Workflow initialized."],
        }

        if run_in_background:
            task = asyncio.create_task(
                self._execute_graph(
                    thread_id=thread_id,
                    project_id=project_id,
                    is_mock=is_mock,
                    graph_input=initial_state,
                )
            )
            self._active_tasks[thread_id] = task
            task.add_done_callback(lambda _t: self._active_tasks.pop(thread_id, None))
            return WorkflowStatusResponse(
                thread_id=thread_id,
                project_id=project_id,
                user_id=payload.user_id,
                execution_status="running",
                is_mock=is_mock,
                max_revisions=self.settings.max_revisions,
                agent_statuses=initial_state["agent_statuses"],
                execution_log=initial_state["execution_log"],
            )

        await self._execute_graph(
            thread_id=thread_id,
            project_id=project_id,
            is_mock=is_mock,
            graph_input=initial_state,
        )
        status = await self.get_workflow_status(thread_id)
        assert status is not None
        return status

    async def _execute_graph(
        self,
        *,
        thread_id: str,
        project_id: Optional[str],
        is_mock: bool,
        graph_input: Any,
    ) -> None:
        """Run or resume the compiled Neon PostgreSQL-checkpointed LangGraph workflow."""
        config = {"configurable": {"thread_id": thread_id}}
        try:
            graph = compile_postgres_workflow(self.db_manager.pool, nodes=self.nodes)
            await graph.ainvoke(graph_input, config=config)
            snapshot = await graph.aget_state(config)
            values = snapshot.values or {}

            if snapshot.interrupts:
                final_status = "awaiting_clarification"
            else:
                final_status = values.get("execution_status", "completed")

            await self._persist_domain_artifacts(
                thread_id=thread_id,
                project_id=project_id,
                values=values,
                is_mock=is_mock,
            )
            await self._update_run_status(
                thread_id=thread_id,
                project_id=project_id,
                status=final_status,
                revision_count=int(values.get("revision_count", 0)),
                error=values.get("error"),
            )
        except Exception as exc:
            logger.exception("Workflow execution error for thread_id=%s", thread_id)
            await self._update_run_status(
                thread_id=thread_id,
                project_id=project_id,
                status="failed",
                error=format_user_facing_error(exc),
            )

    async def resume_workflow(
        self,
        thread_id: str,
        payload: ResumeWorkflowRequest,
        *,
        run_in_background: bool = True,
        user_id: Optional[str] = None,
    ) -> Optional[WorkflowStatusResponse]:
        """Resume an interrupted workflow checkpoint from Neon PostgreSQL."""
        await self._ensure_init()
        run_row = await self._get_run_row(thread_id)
        if run_row is None:
            return None
        if user_id is not None and run_row.get("user_id") != user_id:
            return None

        project_id = run_row["project_id"]
        is_mock = bool(run_row["is_mock"])
        resume_text = payload.clarification_answers or payload.additional_notes or ""
        if not resume_text and payload.approved is not None:
            resume_text = "Approved by user." if payload.approved else "Rejected by user."

        await self._update_run_status(
            thread_id=thread_id,
            project_id=project_id,
            status="running",
            revision_count=int(run_row.get("revision_count", 0)),
        )

        command = Command(resume=resume_text)
        if run_in_background:
            task = asyncio.create_task(
                self._execute_graph(
                    thread_id=thread_id,
                    project_id=project_id,
                    is_mock=is_mock,
                    graph_input=command,
                )
            )
            self._active_tasks[thread_id] = task
            task.add_done_callback(lambda _t: self._active_tasks.pop(thread_id, None))
            status = await self.get_workflow_status(thread_id)
            if status:
                status.execution_status = "running"
            return status

        await self._execute_graph(
            thread_id=thread_id,
            project_id=project_id,
            is_mock=is_mock,
            graph_input=command,
        )
        return await self.get_workflow_status(thread_id)

    async def _get_run_row(self, thread_id: str) -> Optional[dict[str, Any]]:
        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT thread_id, project_id::text AS project_id, user_id::text AS user_id,
                           user_input, is_mock, status, revision_count, error, created_at, updated_at
                    FROM workflow_runs
                    WHERE thread_id = %s
                    """,
                    (thread_id,),
                )
                row = await cur.fetchone()
        return dict(row) if row else None

    async def get_workflow_status(
        self, thread_id: str, user_id: Optional[str] = None
    ) -> Optional[WorkflowStatusResponse]:
        """Load workflow state from LangGraph's Neon PostgreSQL checkpointer."""
        await self._ensure_init()
        run_row = await self._get_run_row(thread_id)
        if run_row is None:
            return None
        if user_id is not None and run_row.get("user_id") != user_id:
            return None

        config = {"configurable": {"thread_id": thread_id}}
        snapshot_values: dict[str, Any] = {}
        has_interrupt = False
        interrupt_questions: list[str] = []
        interrupt_reason: Optional[str] = None

        graph = compile_postgres_workflow(self.db_manager.pool, nodes=self.nodes)
        snapshot = await graph.aget_state(config)
        if snapshot and snapshot.values:
            snapshot_values = snapshot.values
        if snapshot and snapshot.interrupts:
            has_interrupt = True
            for intr in snapshot.interrupts:
                val = getattr(intr, "value", None)
                if isinstance(val, dict):
                    interrupt_questions = val.get("questions", []) or interrupt_questions
                    interrupt_reason = val.get("reason") or interrupt_reason

        req_spec = _coerce_model(snapshot_values.get("requirements_spec"), RequirementsSpec)
        sys_arch = _coerce_model(snapshot_values.get("system_architecture"), SystemArchitecture)
        db_design = _coerce_model(snapshot_values.get("database_infra_design"), DatabaseInfraDesign)
        review = _coerce_model(snapshot_values.get("reviewer_feedback"), ArchitectureReview)

        if has_interrupt:
            exec_status = "awaiting_clarification"
        elif thread_id in self._active_tasks and not self._active_tasks[thread_id].done():
            exec_status = snapshot_values.get("execution_status") or run_row["status"]
        else:
            exec_status = run_row["status"] or snapshot_values.get("execution_status", "unknown")

        if not interrupt_questions and req_spec and has_interrupt:
            interrupt_questions = req_spec.open_questions
            interrupt_reason = req_spec.clarification_reason

        return WorkflowStatusResponse(
            thread_id=thread_id,
            project_id=run_row["project_id"],
            user_id=run_row["user_id"],
            execution_status=exec_status,
            is_mock=bool(run_row["is_mock"]),
            revision_count=int(snapshot_values.get("revision_count", run_row.get("revision_count", 0))),
            max_revisions=int(snapshot_values.get("max_revisions", self.settings.max_revisions)),
            agent_statuses=dict(snapshot_values.get("agent_statuses", {})),
            execution_log=list(snapshot_values.get("execution_log", [])),
            needs_clarification=has_interrupt,
            open_questions=interrupt_questions,
            clarification_reason=interrupt_reason,
            requirements_spec=req_spec,
            system_architecture=sys_arch,
            database_infra_design=db_design,
            reviewer_feedback=review,
            final_report=snapshot_values.get("final_report"),
            error=run_row["error"] or snapshot_values.get("error"),
            metadata={
                "created_at": run_row["created_at"].isoformat() if isinstance(run_row["created_at"], datetime) else str(run_row["created_at"]),
                "updated_at": run_row["updated_at"].isoformat() if isinstance(run_row["updated_at"], datetime) else str(run_row["updated_at"]),
            },
        )

    async def get_report(
        self, thread_id: str, user_id: Optional[str] = None
    ) -> Optional[ReportResponse]:
        """Return the persisted Markdown report and Mermaid diagrams from Neon PostgreSQL."""
        await self._ensure_init()
        async with self.db_manager.connection() as conn:
            async with conn.cursor() as cur:
                if user_id is not None:
                    await cur.execute(
                        """
                        SELECT r.thread_id, r.project_id::text AS project_id, r.project_name,
                               r.report_markdown, r.system_diagram_mermaid, r.er_diagram_mermaid,
                               r.is_mock, r.updated_at, w.status AS execution_status
                        FROM architecture_reports r
                        JOIN workflow_runs w ON r.thread_id = w.thread_id
                        WHERE r.thread_id = %s AND w.user_id = %s
                        """,
                        (thread_id, user_id),
                    )
                else:
                    await cur.execute(
                        """
                        SELECT r.thread_id, r.project_id::text AS project_id, r.project_name,
                               r.report_markdown, r.system_diagram_mermaid, r.er_diagram_mermaid,
                               r.is_mock, r.updated_at, w.status AS execution_status
                        FROM architecture_reports r
                        JOIN workflow_runs w ON r.thread_id = w.thread_id
                        WHERE r.thread_id = %s
                        """,
                        (thread_id,),
                    )
                row = await cur.fetchone()

        if row is not None:
            return ReportResponse(
                thread_id=row["thread_id"],
                project_id=row["project_id"],
                project_name=row["project_name"],
                execution_status=row["execution_status"],
                is_mock=bool(row["is_mock"]),
                report_markdown=row["report_markdown"],
                system_diagram_mermaid=row["system_diagram_mermaid"],
                er_diagram_mermaid=row["er_diagram_mermaid"],
                generated_at=row["updated_at"],
            )

        # Fallback to checkpoint state if report row wasn't written yet
        status = await self.get_workflow_status(thread_id, user_id=user_id)
        if status is None or not status.final_report:
            return None

        project_name = (
            status.requirements_spec.project_name
            if status.requirements_spec
            else "ArchWise Architecture"
        )
        return ReportResponse(
            thread_id=thread_id,
            project_id=status.project_id,
            project_name=project_name,
            execution_status=status.execution_status,
            is_mock=status.is_mock,
            report_markdown=status.final_report,
            system_diagram_mermaid=(
                status.system_architecture.architecture_diagram if status.system_architecture else None
            ),
            er_diagram_mermaid=(
                status.database_infra_design.entity_relationship_diagram
                if status.database_infra_design
                else None
            ),
            generated_at=_utc_now(),
        )
