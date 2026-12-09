# ArchWise — Autonomous Multi-Agent AI Software Architecture Designer

ArchWise is a production-quality multi-agent AI system built with **LangGraph**, **Google Gemini**, **FastAPI**, **Next.js**, and **Neon PostgreSQL**. Given a natural-language description of a software application, four specialized AI agents collaborate through a stateful, checkpointed LangGraph workflow to analyze requirements, design system topology and data/infrastructure layers in parallel, perform critical architecture reviews with bounded revision loops, and generate a structured Markdown technical architecture report with Mermaid.js diagrams.

---

## Key Features

- **Exactly Four Specialized AI Agents** powered by Google Gemini with strict Pydantic v2 structured output validation and retry/repair handling.
- **Genuine LangGraph Orchestration**:
  - Conditional routing for requirement clarity gates (`interrupt()` + `Command(resume=...)`).
  - Parallel execution of System Architect and Database & Infrastructure Architect in the same Pregel superstep.
  - Ordinary (non-LLM) coordinator, merge, and Markdown report generation nodes.
  - Bounded revision loop (up to 3 revisions) targeting only the agent(s) flagged by the Architecture Reviewer.
- **Neon PostgreSQL Cloud Persistence**:
  - Async `psycopg` connection pooling (`AsyncConnectionPool`) configured for Neon (`sslmode=require`, PgBouncer-compatible `prepare_threshold=0`).
  - Versioned SQL migrations (`app/db/migrations/001_initial_schema.sql`, `002_jwt_auth_and_seed_user.sql`) storing `users`, `projects`, `workflow_runs`, `requirements_specs`, `architecture_designs` (including Mermaid diagram sources), `architecture_reviews`, and `architecture_reports`.
  - Official **LangGraph PostgreSQL Checkpointer** (`AsyncPostgresSaver`) persisting workflow state and enabling interruption recovery in Neon.
- **FastAPI Backend & Next.js Frontend with JWT Authentication**:
  - Next.js frontend communicates with FastAPI over same-origin HTTP/JSON (`/api/*`) with Bearer JWT authentication.
  - Renders interactive Mermaid.js system and ER diagrams with zoom/pan/fullscreen, source inspection, and Markdown/PDF report export.
- **Separated Offline Mock Mode**: Explicit `ARCHWISE_MOCK_MODE=true` / `use_mock=true` option for deterministic offline testing without Gemini API calls, clearly tagged so mock data is never confused with real Gemini outputs.

---

## Architecture Diagram

```mermaid
flowchart TD
    UI["Next.js Frontend"] -->|HTTP / JSON (Same Origin /api/*)| API["FastAPI Backend"]
    API -->|Async Pool| Neon[("Neon PostgreSQL\nApp Tables + LangGraph Checkpoints")]
    API --> Graph["LangGraph StateGraph"]

    Graph --> A1["Agent 1: Requirements Analyst\n(Gemini)"]
    A1 -->|Unclear| Clarify["Clarification Interrupt\n(interrupt / resume)"]
    Clarify --> A1
    A1 -->|Clear| Dispatch["Design Dispatch\n(Coordinator Function)"]
    Dispatch --> A2["Agent 2: System Architect\n(Gemini)"]
    Dispatch --> A3["Agent 3: Database & Infra Architect\n(Gemini)"]
    A2 --> Merge["Merge Designs\n(Non-LLM Function)"]
    A3 --> Merge
    Merge --> A4["Agent 4: Architecture Reviewer\n(Gemini)"]
    A4 -->|Rejected & rev < 3| RevDispatch["Revision Dispatch\n(Targeted Routing)"]
    RevDispatch --> A2
    RevDispatch --> A3
    A4 -->|Approved or rev >= 3| Report["Report Generator\n(Non-LLM Function)"]
    Report --> ENDNode(["Final Markdown Report"])
```

---

## Multi-Agent Workflow & Responsibilities

| Component | Type | Responsibilities |
|---|---|---|
| **Agent 1: Requirements Analyst** | LLM Agent | Extracts functional/non-functional requirements, user roles, expected scale, constraints, assumptions, and open questions; triggers clarification interrupt if input is severely underspecified. |
| **Agent 2: System Architect** | LLM Agent | Selects architecture style (Monolith, Modular Monolith, Microservices, Hybrid), defines service boundaries, communication protocols (REST/GraphQL/gRPC/WebSockets), API gateway/auth, tech stack, trade-offs, and Mermaid system diagram. |
| **Agent 3: Database & Infra Architect** | LLM Agent | Recommends relational/document/key-value/graph datastores, designs schemas & indexes, generates Mermaid `erDiagram`, defines caching, messaging/queues, deployment topology, scaling, and reliability/backups. |
| **Agent 4: Architecture Reviewer** | LLM Agent | Audits combined system + data designs for missing requirements, security flaws, scalability bottlenecks, cross-agent inconsistencies, and over-engineering; approves or rejects with targeted `revision_instructions`. |
| **Coordinator / Merge / Report Nodes** | Ordinary Functions | Dispatch parallel design runs, merge state safely, enforce the 3-revision cap, and format the 14-section Markdown report. |

---

## LangGraph Concepts Demonstrated

- `StateGraph` with typed `ArchWiseState` and custom parallel-safe reducers (`merge_dicts`, `operator.add`).
- Parallel fan-out (`design_dispatch` -> `system_architect` & `database_architect`) and fan-in (`merge_designs`).
- Conditional edges (`route_after_requirements`, `route_after_merge`, `route_after_review`, `route_revision_targets`).
- Human-in-the-loop pause/resume via `langgraph.types.interrupt()` and `Command(resume=...)`.
- Bounded cyclic revision graph preventing infinite loops (`MAX_REVISIONS=3`).
- Persistent checkpointing with `langgraph-checkpoint-postgres` (`AsyncPostgresSaver`) backed by Neon PostgreSQL.

---

## Technology Stack

- **Language:** Python 3.11+
- **Orchestration:** LangGraph, LangChain (`langchain-google-genai`), LangSmith (optional)
- **LLM Provider:** Google Gemini API (configurable via `GEMINI_MODEL`)
- **Database & Checkpointing:** Neon PostgreSQL, `psycopg[binary,pool]`, `langgraph-checkpoint-postgres` (`AsyncPostgresSaver`)
- **Backend:** FastAPI, Uvicorn, Pydantic v2
- **Frontend:** Next.js 16 (TypeScript, Tailwind CSS, Geist Sans/Mono, Mermaid.js, Lucide Icons)
- **Testing:** Pytest, `pytest-asyncio`
- **Deployment:** Single-project Vercel deployment via Vercel Services (`vercel.json`)

---

## Project Structure

```text
Archwise/
├── app/
│   ├── agents/
│   │   ├── base.py
│   │   ├── mock_responses.py
│   │   ├── requirements_analyst.py
│   │   ├── system_architect.py
│   │   ├── database_architect.py
│   │   └── architecture_reviewer.py
│   ├── api/
│   │   └── routes.py
│   ├── config/
│   │   └── settings.py
│   ├── db/
│   │   ├── connection.py
│   │   ├── migrations.py
│   │   └── migrations/
│   │       ├── 001_initial_schema.sql
│   │       └── 002_jwt_auth_and_seed_user.sql
│   ├── graph/
│   │   ├── state.py
│   │   ├── nodes.py
│   │   ├── edges.py
│   │   └── workflow.py
│   ├── schemas/
│   │   ├── api.py
│   │   ├── requirements.py
│   │   ├── architecture.py
│   │   └── review.py
│   ├── services/
│   │   ├── auth.py
│   │   ├── project_service.py
│   │   └── report_generator.py
│   └── main.py
├── web/
│   ├── next.config.ts
│   ├── package.json
│   └── src/
├── tests/
│   ├── conftest.py
│   ├── test_agents.py
│   ├── test_api.py
│   ├── test_auth.py
│   ├── test_database.py
│   └── test_workflow.py
├── .env.example
├── .gitignore
├── .python-version
├── pyproject.toml
├── requirements.txt
├── vercel.json
└── README.md
```

---

## Installation & Neon PostgreSQL Setup

### 1. Create a Virtual Environment & Install Dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Provision a Neon PostgreSQL Database

1. Create a project and database (e.g., `archwise`) in the [Neon Console](https://console.neon.tech/).
2. Copy the PostgreSQL connection string (either direct or `-pooler` endpoint), e.g.:
   `postgresql://<user>:<password>@<endpoint>.aws.neon.tech/archwise?sslmode=require`
3. Tables and LangGraph checkpoint schemas are created automatically on FastAPI startup via `app/db/migrations.py` (`001_initial_schema.sql` + `AsyncPostgresSaver.setup()`).

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and populate your credentials:

```bash
cp .env.example .env
```

Required variables in `.env`:

- `GOOGLE_API_KEY`: Your Google Gemini API key.
- `GEMINI_MODEL`: e.g., `gemini-3.5-flash-lite` (configurable).
- `DATABASE_URL`: Your Neon PostgreSQL connection string (`sslmode=require`).
- Optional pool tuning: `DB_POOL_MIN_SIZE`, `DB_POOL_MAX_SIZE`, `DB_POOL_TIMEOUT`.
- Optional tracing: `LANGCHAIN_TRACING_V2=true`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT=archwise`.

---

## Running the Application

### Start the FastAPI Backend

```bash
# Recommended cross-platform entrypoint (configures SelectorEventLoop on Windows for psycopg3):
python -m app.main

# Or via uvicorn directly:
uvicorn app.main:app --host 127.0.0.1 --port 8000 --loop app.db.connection:selector_loop_factory
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

### Start the Next.js Frontend

In a second terminal:

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3000` in your browser. In local development, Next.js proxies `/api/*` and `/health` to the local FastAPI server (`http://127.0.0.1:8000` by default, configurable via `BACKEND_URL`). On Vercel production, routing is handled at the edge via `vercel.json` Services rewrites on the same domain.

---

## Deploying to Vercel (One Project via Vercel Services)

ArchWise deploys as **one Vercel project** sharing a single domain using [vercel.json](vercel.json):

- `frontend` service (`root: "web/"`, `framework: "nextjs"`) serves `/` and all UI routes.
- `backend` service (`root: "."`, `framework: "fastapi"`, `entrypoint: "app.main:app"`, `maxDuration: 300`) handles `/api/*` and `/health`.
- Python dependencies and Python `3.12` version are declared in `pyproject.toml` and `.python-version`.
- Under Vercel serverless (`VERCEL=1`), `DatabaseManager` uses serverless-safe pool sizing (`min_size=0`, bounded `max_size`) and workflow `generate`/`resume` calls execute inline within the Fluid Compute execution window (`maxDuration: 300`) so LangGraph agent runs are not terminated mid-flight after returning a response.

### Vercel Import & Environment Setup

1. Go to **Vercel Dashboard -> Add New -> Project** and import your GitHub repository.
2. Keep **Root Directory** as `.` (repository root — do **not** point Root Directory at `web/`) so Vercel reads the root `vercel.json`.
3. Add **server-side** Environment Variables (never prefix secrets with `NEXT_PUBLIC_`):
   - `GOOGLE_API_KEY`: Your Google Gemini API key.
   - `GEMINI_MODEL`: e.g. `gemini-3.5-flash-lite`
   - `DATABASE_URL`: Your Neon PostgreSQL pooled connection string (`-pooler...sslmode=require`).
   - `JWT_SECRET_KEY`: A strong random 32+ character signing secret.
   - Optional: `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT`.
4. Deploy. Both Next.js (`/`) and FastAPI (`/api/*`, `/api/health`) will build and serve under the same domain.

---

## API Documentation

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Returns backend readiness, Gemini API key status, and Neon PostgreSQL connection status. |
| `POST` | `/api/auth/register` | Registers a new user and returns a signed JWT access token. |
| `POST` | `/api/auth/login` | Authenticates via email/password and returns a signed JWT access token. |
| `GET` | `/api/auth/me` | Returns the currently authenticated user profile. |
| `POST` | `/api/projects` | Creates a new software architecture project owned by the authenticated user. |
| `GET` | `/api/projects` | Lists saved projects owned by the authenticated user. |
| `GET` | `/api/projects/{project_id}` | Retrieves project details. |
| `GET` | `/api/runs` | Lists recent LangGraph workflow executions owned by the authenticated user. |
| `POST` | `/api/architecture/generate` | Starts the LangGraph workflow (`?wait=true` optional locally; runs inline on Vercel). |
| `GET` | `/api/architecture/{thread_id}` | Retrieves workflow status, agent progress, clarification prompts, and generated artifacts. |
| `GET` | `/api/architecture/{thread_id}/report` | Retrieves the persisted Markdown report and Mermaid diagrams. |
| `POST` | `/api/architecture/{thread_id}/resume` | Resumes a paused workflow checkpoint from Neon PostgreSQL after clarification or approval. |

---

## Running Tests

All unit and integration tests use deterministic mocks so no paid Gemini or external database calls are required:

```bash
pytest -v
```

---

## Screenshots

- `[Screenshot Placeholder: Dashboard — Projects & Recent Architecture Reports]`
- `[Screenshot Placeholder: New Project Form]`
- `[Screenshot Placeholder: Agent Execution — Live Status & Reviewer Feedback]`
- `[Screenshot Placeholder: Architecture Results — Mermaid Diagrams & Markdown Export]`

---

## Known Limitations & Future Improvements

- **Live Streaming Tokens:** Current UI polls `/api/architecture/{thread_id}` for node-level status rather than streaming token deltas over SSE/WebSockets.
- **Serverless Duration:** On Vercel Serverless (`VERCEL=1`), LangGraph runs complete inline within Fluid Compute's `maxDuration` (`300s` default); multi-revision runs or upstream API retries exceeding the edge HTTP window can be moved to Vercel Queues/Workflows if needed.
- **Cost Estimation & IaC Export:** Future releases can translate `DatabaseInfraDesign` into Terraform/Bicep templates and rough cloud cost ranges.
