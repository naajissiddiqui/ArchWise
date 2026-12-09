import { clearStoredSession, getStoredToken } from "@/lib/auth";
import { formatApiValidationDetail } from "@/lib/errors";
import type {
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
  WorkflowRunItem,
  WorkflowStatusResponse,
} from "@/types/archwise";

const BASE = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const authHeaders: Record<string, string> = token
    ? { Authorization: `Bearer ${token}` }
    : {};

  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders,
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        detail = formatApiValidationDetail(data.detail);
      }
    } catch {
      const txt = await res.text();
      if (txt) detail = txt;
    }
    if (
      res.status === 401 &&
      !path.startsWith("/api/auth/login") &&
      !path.startsWith("/api/auth/register")
    ) {
      clearStoredSession();
    }
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export const archwiseApi = {
  getHealth: () => request<HealthResponse>("/api/health"),

  login: (payload: LoginRequest) =>
    request<AuthTokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  register: (payload: RegisterRequest) =>
    request<AuthTokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  me: () => request<UserResponse>("/api/auth/me"),

  listProjects: (limit = 100) => request<ProjectResponse[]>(`/api/projects?limit=${limit}`),

  createProject: (payload: ProjectCreateRequest) =>
    request<ProjectResponse>("/api/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listRuns: (limit = 100) => request<WorkflowRunItem[]>(`/api/runs?limit=${limit}`),

  generateArchitecture: (payload: GenerateArchitectureRequest) =>
    request<WorkflowStatusResponse>("/api/architecture/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getWorkflowStatus: (threadId: string) =>
    request<WorkflowStatusResponse>(`/api/architecture/${encodeURIComponent(threadId)}`),

  getReport: (threadId: string) =>
    request<ReportResponse>(`/api/architecture/${encodeURIComponent(threadId)}/report`),

  resumeWorkflow: (threadId: string, payload: ResumeWorkflowRequest) =>
    request<WorkflowStatusResponse>(`/api/architecture/${encodeURIComponent(threadId)}/resume`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export function isActiveStatus(status?: string | null): boolean {
  if (!status) return false;
  return [
    "running",
    "analyzing_requirements",
    "designing",
    "reviewing",
    "revising",
  ].includes(status);
}

export function isTerminalSuccessStatus(status?: string | null): boolean {
  return status === "completed" || status === "completed_with_warnings";
}

export function formatRelativeTime(isoString?: string | null): string {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return "just now";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}
