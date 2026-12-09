"""Tests for Neon PostgreSQL configuration, connection handling, migrations, and persistence."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import uuid

import pytest

from app.config.settings import Settings
from app.db.connection import DatabaseConfigError, DatabaseManager
from app.db.migrations import run_migrations
from app.schemas.api import ProjectCreateRequest, RegisterRequest
from app.services.project_service import ProjectService


def test_settings_database_url_normalization():
    """Settings normalizes postgres:// URLs and adds sslmode=require for Neon."""
    s1 = Settings(
        DATABASE_URL="postgres://user:pass@ep-cool-host.us-east-2.aws.neon.tech/archwise",
        _env_file=None,
    )
    assert s1.has_database_url is True
    assert s1.effective_database_url == (
        "postgresql://user:pass@ep-cool-host.us-east-2.aws.neon.tech/archwise?sslmode=require"
    )

    s2 = Settings(
        DATABASE_URL="",
        PGHOST="ep-pg.neon.tech",
        PGUSER="neondb_owner",
        PGPASSWORD="secret",
        PGDATABASE="archwise",
        _env_file=None,
    )
    assert s2.has_database_url is True
    assert "neondb_owner:secret@ep-pg.neon.tech:5432/archwise?sslmode=require" in s2.effective_database_url

    s_empty = Settings(DATABASE_URL="", PGHOST="", _env_file=None)
    assert s_empty.has_database_url is False


@pytest.mark.asyncio
async def test_database_manager_missing_url_raises_config_error():
    """Opening DatabaseManager without DATABASE_URL raises DatabaseConfigError."""
    settings = Settings(DATABASE_URL="", PGHOST="", _env_file=None)
    manager = DatabaseManager(settings=settings)
    with pytest.raises(DatabaseConfigError):
        await manager.open()


class _FakeCursor:
    def __init__(self, state: dict):
        self.state = state
        self._last_rows = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def execute(self, query: str, params=None):
        self.state["queries"].append((query.strip(), params))
        q = " ".join(query.split()).upper()

        if q.startswith("SELECT VERSION FROM SCHEMA_MIGRATIONS"):
            self._last_rows = [{"version": v} for v in self.state["migrations"]]
        elif q.startswith("INSERT INTO SCHEMA_MIGRATIONS"):
            self.state["migrations"].add(params[0])
            self._last_rows = []
        elif q.startswith("INSERT INTO USERS"):
            uid, email, full_name = params[0], params[1], params[2]
            if len(params) == 6 and "PASSWORD_HASH" in q:
                role = "owner" if "'OWNER'" in q else "architect"
                pwd_hash, created_at, updated_at = params[3], params[4], params[5]
            else:
                role, created_at, updated_at = params[3], params[4], params[5]
                pwd_hash = None
            existing = self.state["users"].get(email)
            if existing:
                row = {
                    **existing,
                    "password_hash": existing.get("password_hash") or pwd_hash,
                    "updated_at": updated_at,
                }
            else:
                row = {
                    "user_id": uid,
                    "email": email,
                    "full_name": full_name,
                    "role": role,
                    "password_hash": pwd_hash,
                    "created_at": created_at,
                    "updated_at": updated_at,
                }
            self.state["users"][email] = row
            self._last_rows = [row]
        elif "FROM USERS WHERE LOWER(EMAIL) =" in q:
            row = self.state["users"].get(params[0])
            self._last_rows = [row] if row else []
        elif "FROM USERS WHERE USER_ID =" in q:
            row = next((u for u in self.state["users"].values() if u["user_id"] == params[0]), None)
            self._last_rows = [row] if row else []
        elif q.startswith("UPDATE PROJECTS SET USER_ID ="):
            for proj in self.state["projects"].values():
                if proj.get("user_id") is None:
                    proj["user_id"] = params[0]
            self._last_rows = []
        elif q.startswith("UPDATE WORKFLOW_RUNS SET USER_ID ="):
            self._last_rows = []
        elif q.startswith("INSERT INTO PROJECTS"):
            pid, uid, pname, desc, scale, constraints, tech, created_at, updated_at = params
            row = {
                "project_id": pid,
                "user_id": uid,
                "project_name": pname,
                "description": desc,
                "expected_scale": scale,
                "constraints": constraints,
                "preferred_technologies": tech,
                "latest_thread_id": None,
                "latest_status": "created",
                "created_at": created_at,
                "updated_at": updated_at,
            }
            self.state["projects"][pid] = row
            self._last_rows = [row]
        elif "FROM PROJECTS WHERE PROJECT_ID = %S AND USER_ID = %S" in q:
            row = self.state["projects"].get(params[0])
            self._last_rows = [row] if (row and row.get("user_id") == params[1]) else []
        elif "FROM PROJECTS WHERE PROJECT_ID =" in q:
            row = self.state["projects"].get(params[0])
            self._last_rows = [row] if row else []
        elif "FROM PROJECTS WHERE USER_ID =" in q:
            self._last_rows = [p for p in self.state["projects"].values() if p.get("user_id") == params[0]]
        elif "FROM PROJECTS ORDER BY UPDATED_AT DESC" in q:
            self._last_rows = list(self.state["projects"].values())
        else:
            self._last_rows = []

    async def fetchall(self):
        return list(self._last_rows)

    async def fetchone(self):
        return self._last_rows[0] if self._last_rows else None


class _FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeConnection:
    def __init__(self, state: dict):
        self.state = state

    def cursor(self):
        return _FakeCursor(self.state)

    def transaction(self):
        return _FakeTransaction()


class _FakeDatabaseManager:
    def __init__(self):
        self.state = {
            "queries": [],
            "migrations": set(),
            "users": {},
            "projects": {},
        }
        self.pool = object()

    async def open(self):
        return None

    async def close(self):
        return None

    async def health_check(self):
        return True

    @asynccontextmanager
    async def connection(self):
        yield _FakeConnection(self.state)


@pytest.mark.asyncio
async def test_migrations_apply_idempotently_and_setup_checkpointer(monkeypatch):
    """Migrations run SQL once per version and call AsyncPostgresSaver.setup()."""
    setup_called = 0

    class FakeSaver:
        def __init__(self, pool):
            self.pool = pool

        async def setup(self):
            nonlocal setup_called
            setup_called += 1

    monkeypatch.setattr("app.db.migrations.AsyncPostgresSaver", FakeSaver)

    fake_db = _FakeDatabaseManager()
    first = await run_migrations(fake_db)
    second = await run_migrations(fake_db)

    assert first == ["001_initial_schema.sql", "002_jwt_auth_and_seed_user.sql"]
    assert second == []
    assert setup_called == 2


@pytest.mark.asyncio
async def test_project_service_persists_users_and_projects_in_postgres(monkeypatch):
    """ProjectService creates users and projects against the async PostgreSQL manager."""
    class FakeSaver:
        def __init__(self, pool):
            pass

        async def setup(self):
            return None

    monkeypatch.setattr("app.db.migrations.AsyncPostgresSaver", FakeSaver)

    fake_db = _FakeDatabaseManager()
    settings = Settings(DATABASE_URL="postgresql://u:p@ep-x.neon.tech/db?sslmode=require", _env_file=None)
    service = ProjectService(db_manager=fake_db, settings=settings)
    await service.initialize()

    user = await service.register_user(
        RegisterRequest(
            email="lead@archwise.dev",
            full_name="Lead Architect",
            password="Password123!",
        )
    )
    assert user.email == "lead@archwise.dev"

    project = await service.create_project(
        ProjectCreateRequest(
            project_name="Food Delivery Core",
            description="Swiggy-like food delivery platform for 100k users.",
            user_id=user.user_id,
            expected_scale="100,000 users",
        )
    )
    assert project.project_name == "Food Delivery Core"
    assert project.user_id == user.user_id

    fetched = await service.get_project(project.project_id)
    assert fetched is not None
    assert fetched.project_id == project.project_id


@pytest.mark.asyncio
async def test_project_service_persists_designs_mermaid_reviews_and_reports(monkeypatch):
    """Verify domain artifacts (requirements, Mermaid diagrams, reviews, reports) persist to PostgreSQL."""
    from app.agents.mock_responses import (
        mock_architecture_review,
        mock_database_infra_design,
        mock_requirements_analysis,
        mock_system_architecture,
    )
    from app.services.report_generator import generate_architecture_report

    class FakeSaver:
        def __init__(self, pool):
            pass

        async def setup(self):
            return None

    monkeypatch.setattr("app.db.migrations.AsyncPostgresSaver", FakeSaver)

    fake_db = _FakeDatabaseManager()
    settings = Settings(DATABASE_URL="postgresql://u:p@ep-x.neon.tech/db?sslmode=require", _env_file=None)
    service = ProjectService(db_manager=fake_db, settings=settings)
    await service.initialize()

    req = mock_requirements_analysis("Build a food delivery platform supporting 100,000 users.")
    sys_arch = mock_system_architecture(req)
    db_design = mock_database_infra_design(req)
    review = mock_architecture_review(req, sys_arch, db_design)
    report_md = generate_architecture_report(
        requirements=req,
        system_architecture=sys_arch,
        database_infra_design=db_design,
        reviewer_feedback=review,
        is_mock=True,
    )

    await service._persist_domain_artifacts(
        thread_id="thread-pg-1",
        project_id="00000000-0000-0000-0000-000000000001",
        values={
            "requirements_spec": req,
            "system_architecture": sys_arch,
            "database_infra_design": db_design,
            "reviewer_feedback": review,
            "final_report": report_md,
            "revision_count": 0,
        },
        is_mock=True,
    )

    executed_sql = "\n".join(q for q, _ in fake_db.state["queries"])
    assert "INSERT INTO requirements_specs" in executed_sql
    assert "INSERT INTO architecture_designs" in executed_sql
    assert "INSERT INTO architecture_reviews" in executed_sql
    assert "INSERT INTO architecture_reports" in executed_sql

    design_params = [p for q, p in fake_db.state["queries"] if "INSERT INTO architecture_designs" in q][0]
    assert "flowchart TD" in design_params[5]  # system_diagram_mermaid
    assert "erDiagram" in design_params[6]     # er_diagram_mermaid


def test_compile_postgres_workflow_uses_async_postgres_saver(monkeypatch):
    """compile_postgres_workflow compiles StateGraph with AsyncPostgresSaver."""
    from langgraph.checkpoint.memory import MemorySaver
    from app.graph.workflow import compile_postgres_workflow

    captured = {}

    def fake_saver(pool):
        captured["pool"] = pool
        return MemorySaver()

    monkeypatch.setattr("app.graph.workflow.AsyncPostgresSaver", fake_saver)
    sentinel_pool = object()
    compiled = compile_postgres_workflow(sentinel_pool)  # type: ignore[arg-type]
    assert captured["pool"] is sentinel_pool
    assert compiled is not None

