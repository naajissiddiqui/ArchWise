-- Initial Neon PostgreSQL schema for ArchWise

CREATE TABLE IF NOT EXISTS users (
    user_id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'architect',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS projects (
    project_id UUID PRIMARY KEY,
    user_id UUID REFERENCES users(user_id) ON DELETE SET NULL,
    project_name TEXT NOT NULL,
    description TEXT NOT NULL,
    expected_scale TEXT,
    constraints TEXT,
    preferred_technologies TEXT,
    latest_thread_id TEXT,
    latest_status TEXT NOT NULL DEFAULT 'created',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_projects_updated_at ON projects (updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_projects_user_id ON projects (user_id);

CREATE TABLE IF NOT EXISTS workflow_runs (
    thread_id TEXT PRIMARY KEY,
    project_id UUID REFERENCES projects(project_id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(user_id) ON DELETE SET NULL,
    user_input TEXT NOT NULL,
    is_mock BOOLEAN NOT NULL DEFAULT FALSE,
    status TEXT NOT NULL,
    revision_count INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_workflow_runs_updated_at ON workflow_runs (updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_workflow_runs_project_id ON workflow_runs (project_id);

CREATE TABLE IF NOT EXISTS requirements_specs (
    spec_id UUID PRIMARY KEY,
    thread_id TEXT NOT NULL UNIQUE REFERENCES workflow_runs(thread_id) ON DELETE CASCADE,
    project_id UUID REFERENCES projects(project_id) ON DELETE CASCADE,
    project_name TEXT NOT NULL,
    project_description TEXT NOT NULL,
    expected_scale TEXT NOT NULL,
    needs_clarification BOOLEAN NOT NULL DEFAULT FALSE,
    spec_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS architecture_designs (
    design_id UUID PRIMARY KEY,
    thread_id TEXT NOT NULL REFERENCES workflow_runs(thread_id) ON DELETE CASCADE,
    project_id UUID REFERENCES projects(project_id) ON DELETE CASCADE,
    revision_number INTEGER NOT NULL DEFAULT 0,
    architecture_style TEXT NOT NULL,
    system_diagram_mermaid TEXT NOT NULL,
    er_diagram_mermaid TEXT NOT NULL,
    system_architecture_json JSONB NOT NULL,
    database_infra_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (thread_id, revision_number)
);

CREATE INDEX IF NOT EXISTS idx_arch_designs_thread ON architecture_designs (thread_id, revision_number DESC);

CREATE TABLE IF NOT EXISTS architecture_reviews (
    review_id UUID PRIMARY KEY,
    thread_id TEXT NOT NULL REFERENCES workflow_runs(thread_id) ON DELETE CASCADE,
    project_id UUID REFERENCES projects(project_id) ON DELETE CASCADE,
    revision_number INTEGER NOT NULL DEFAULT 0,
    approval_status TEXT NOT NULL,
    overall_score INTEGER NOT NULL,
    severity TEXT NOT NULL,
    review_summary TEXT NOT NULL,
    review_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (thread_id, revision_number)
);

CREATE INDEX IF NOT EXISTS idx_arch_reviews_thread ON architecture_reviews (thread_id, revision_number DESC);

CREATE TABLE IF NOT EXISTS architecture_reports (
    report_id UUID PRIMARY KEY,
    thread_id TEXT NOT NULL UNIQUE REFERENCES workflow_runs(thread_id) ON DELETE CASCADE,
    project_id UUID REFERENCES projects(project_id) ON DELETE CASCADE,
    project_name TEXT NOT NULL,
    report_markdown TEXT NOT NULL,
    system_diagram_mermaid TEXT,
    er_diagram_mermaid TEXT,
    is_mock BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_arch_reports_updated_at ON architecture_reports (updated_at DESC);
