"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  ChevronRight,
  CornerUpLeft,
  FileText,
  Loader2,
  RotateCcw,
} from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { Skeleton } from "@/components/ui/Skeleton";
import { archwiseApi, isActiveStatus, isTerminalSuccessStatus } from "@/lib/api";
import type { WorkflowStatusResponse } from "@/types/archwise";

interface ExecutionViewProps {
  threadId: string;
}

type AgentKey =
  | "requirements_analyst"
  | "system_architect"
  | "database_architect"
  | "architecture_reviewer";

function formatDuration(createdAt?: unknown, updatedAt?: unknown, active?: boolean): string {
  if (typeof createdAt !== "string") return "—";
  const start = new Date(createdAt).getTime();
  if (Number.isNaN(start)) return "—";
  const end =
    !active && typeof updatedAt === "string" ? new Date(updatedAt).getTime() : Date.now();
  const sec = Math.max(0, Math.round((end - start) / 1000));
  if (sec < 60) return `${sec}s`;
  const mins = Math.floor(sec / 60);
  const rem = sec % 60;
  return `${mins}m ${rem}s`;
}

export function ExecutionView({ threadId }: ExecutionViewProps) {
  const [data, setData] = useState<WorkflowStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [answers, setAnswers] = useState("");
  const [resuming, setResuming] = useState(false);
  const [expanded, setExpanded] = useState<Record<AgentKey, boolean>>({
    requirements_analyst: false,
    system_architect: false,
    database_architect: false,
    architecture_reviewer: true,
  });

  const toggleExpand = (key: AgentKey) => {
    setExpanded((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const fetchStatus = useCallback(async () => {
    try {
      const res = await archwiseApi.getWorkflowStatus(threadId);
      setData(res);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch workflow status.");
    } finally {
      setLoading(false);
    }
  }, [threadId]);

  useEffect(() => {
    let active = true;
    archwiseApi
      .getWorkflowStatus(threadId)
      .then((res) => {
        if (!active) return;
        setData(res);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to fetch workflow status.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [threadId]);

  useEffect(() => {
    if (!data || !isActiveStatus(data.execution_status)) return;
    const interval = setInterval(fetchStatus, 2000);
    return () => clearInterval(interval);
  }, [data, fetchStatus]);

  const handleResume = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!answers.trim()) return;
    setResuming(true);
    try {
      const updated = await archwiseApi.resumeWorkflow(threadId, {
        clarification_answers: answers.trim(),
      });
      setData(updated);
      setAnswers("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to resume workflow.");
    } finally {
      setResuming(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-12 w-72" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (error && !data) {
    return (
      <EmptyState
        tone="error"
        title="Unable to load workflow execution"
        description={error}
        actionLabel="Retry"
        onAction={fetchStatus}
      />
    );
  }

  if (!data) return null;

  const statuses = data.agent_statuses ?? {};
  const reqStatus = statuses.requirements_analyst ?? "pending";
  const sysStatus = statuses.system_architect ?? "pending";
  const dbStatus = statuses.database_architect ?? "pending";
  const revStatus = statuses.architecture_reviewer ?? "pending";

  const active = isActiveStatus(data.execution_status);
  const done = isTerminalSuccessStatus(data.execution_status);
  const elapsed = formatDuration(data.metadata?.created_at, data.metadata?.updated_at, active);
  const hasRevisionLoop =
    data.revision_count > 0 || data.reviewer_feedback?.approval_status === "rejected";

  const req = data.requirements_spec;
  const sys = data.system_architecture;
  const db = data.database_infra_design;
  const rev = data.reviewer_feedback;

  const nodeCardStyle = (st: string) => {
    if (st === "running" || st === "revising") {
      return "border-[#2563EB] bg-white ring-2 ring-[#2563EB]/10";
    }
    if (st === "failed") return "border-rose-300 bg-white";
    if (st === "completed") return "border-zinc-200 bg-white";
    return "border-zinc-200 bg-zinc-50/80";
  };

  const connectorLineClass = (reached: boolean) =>
    reached ? "bg-[#2563EB]" : "bg-zinc-300";

  const parallelReached =
    sysStatus !== "pending" || dbStatus !== "pending" || reqStatus === "completed";
  const reviewReached = revStatus !== "pending" || Boolean(rev);
  const reportReached = done || Boolean(data.final_report);

  return (
    <div className="space-y-7">
      {/* Execution Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-zinc-200 pb-5 sm:flex-row sm:items-end">
        <div>
          <h1 className="type-title">{req?.project_name ?? "LangGraph Execution"}</h1>
          <div className="type-body mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-zinc-500">
            <StatusBadge status={data.execution_status} />
            <span>·</span>
            <span>Duration {elapsed}</span>
            {data.is_mock && <span className="text-amber-700">(mock mode)</span>}
          </div>
        </div>

        {done && (
          <div className="flex items-center gap-2.5">
            <Link
              href={`/results/${threadId}`}
              className="type-body inline-flex h-9 items-center gap-1.5 rounded-md bg-[#2563EB] px-4 font-medium text-white hover:bg-[#1D4ED8]"
            >
              Open report <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        )}
      </div>

      {data.error && <ErrorAlert error={data.error} />}

      {/* Clarification Gate */}
      {(data.needs_clarification || data.execution_status === "awaiting_clarification") && (
        <div className="rounded-lg border border-amber-300 bg-amber-50/50 p-5">
          <div className="type-heading mb-2 flex items-center gap-2 text-amber-950">
            <AlertTriangle className="h-4 w-4 text-amber-600" />
            Clarification required
          </div>
          {data.clarification_reason && (
            <p className="type-body mb-3 text-amber-900">{data.clarification_reason}</p>
          )}
          <ol className="type-body mb-4 list-decimal space-y-1.5 pl-5 text-amber-950">
            {data.open_questions.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ol>

          <form onSubmit={handleResume} className="space-y-3">
            <textarea
              rows={3}
              value={answers}
              onChange={(e) => setAnswers(e.target.value)}
              placeholder="Provide clarification answers to resume the workflow..."
              className="type-body w-full rounded-md border border-amber-300 bg-white px-3.5 py-2 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none"
            />
            <Button type="submit" variant="primary" disabled={resuming || !answers.trim()}>
              {resuming ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <RotateCcw className="h-4 w-4" />
              )}
              Resume workflow
            </Button>
          </form>
        </div>
      )}

      {/* LangGraph DAG Visualization */}
      <section className="bg-blueprint-grid rounded-lg border border-zinc-200 p-5 sm:p-8">
        <div className="mx-auto max-w-4xl">
          {/* Stage 1: Requirements Analyst */}
          <div className="mx-auto max-w-xl">
            <div className={`rounded-lg border transition-colors ${nodeCardStyle(reqStatus)}`}>
              <button
                type="button"
                onClick={() => toggleExpand("requirements_analyst")}
                aria-expanded={expanded.requirements_analyst}
                className="flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  {expanded.requirements_analyst ? (
                    <ChevronDown className="h-4 w-4 shrink-0 text-zinc-400" />
                  ) : (
                    <ChevronRight className="h-4 w-4 shrink-0 text-zinc-400" />
                  )}
                  <div className="min-w-0">
                    <div className="type-heading truncate">Requirements Analyst</div>
                    <div className="type-body mt-0.5 truncate text-zinc-500">
                      {req
                        ? `${req.functional_requirements.length} functional, ${req.non_functional_requirements.length} NFRs, ${req.user_roles.length} roles`
                        : "Analyzes natural-language requirements and clarity gate"}
                    </div>
                  </div>
                </div>
                <StatusBadge status={reqStatus} />
              </button>

              {expanded.requirements_analyst && req && (
                <div className="type-body space-y-3 border-t border-zinc-100 px-4 py-3.5">
                  <p className="text-zinc-600">{req.project_description}</p>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <div className="mb-1 font-medium text-zinc-900">Functional requirements</div>
                      <ul className="space-y-1 text-zinc-600">
                        {req.functional_requirements.slice(0, 6).map((item, idx) => (
                          <li key={idx}>• {item}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <div className="mb-1 font-medium text-zinc-900">Scale &amp; constraints</div>
                      <p className="text-zinc-600">{req.expected_scale}</p>
                      <ul className="mt-1.5 space-y-1 text-zinc-500">
                        {req.constraints.slice(0, 4).map((c, idx) => (
                          <li key={idx}>• {c}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Parallel Split Connectors */}
          <div className="mx-auto flex max-w-xl flex-col items-center">
            <div className={`h-5 w-px ${connectorLineClass(parallelReached)}`} />
          </div>
          <div className="hidden md:block">
            <div className="mx-auto w-1/2 border-t border-zinc-300" />
            <div className="grid grid-cols-2">
              <div className="flex justify-center">
                <div className={`h-5 w-px ${connectorLineClass(sysStatus !== "pending")}`} />
              </div>
              <div className="flex justify-center">
                <div className={`h-5 w-px ${connectorLineClass(dbStatus !== "pending")}`} />
              </div>
            </div>
          </div>

          {/* Stage 2: Parallel Execution */}
          <div className="space-y-2">
            <div className="flex items-center justify-center">
              <span className="type-body rounded border border-zinc-200 bg-white px-3 py-0.5 font-medium text-zinc-500">
                Parallel execution
              </span>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {/* System Architect */}
              <div className={`rounded-lg border transition-colors ${nodeCardStyle(sysStatus)}`}>
                <button
                  type="button"
                  onClick={() => toggleExpand("system_architect")}
                  aria-expanded={expanded.system_architect}
                  className="flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    {expanded.system_architect ? (
                      <ChevronDown className="h-4 w-4 shrink-0 text-zinc-400" />
                    ) : (
                      <ChevronRight className="h-4 w-4 shrink-0 text-zinc-400" />
                    )}
                    <div className="min-w-0">
                      <div className="type-heading truncate">System Architect</div>
                      <div className="type-body mt-0.5 truncate text-zinc-500">
                        {sys
                          ? `${sys.services.length} services, ${sys.api_design.length} APIs`
                          : "Service boundaries, protocols, and diagram"}
                      </div>
                    </div>
                  </div>
                  <StatusBadge status={sysStatus} />
                </button>

                {expanded.system_architect && sys && (
                  <div className="type-body space-y-2.5 border-t border-zinc-100 px-4 py-3.5">
                    <div className="font-medium text-zinc-900">{sys.architecture_style}</div>
                    <p className="text-zinc-600">{sys.design_rationale}</p>
                    <div>
                      <div className="mb-1 font-medium text-zinc-900">Services</div>
                      <ul className="space-y-1 text-zinc-600">
                        {sys.services.map((s) => (
                          <li key={s.name}>• {s.name}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}
              </div>

              {/* Database & Infra Architect */}
              <div className={`rounded-lg border transition-colors ${nodeCardStyle(dbStatus)}`}>
                <button
                  type="button"
                  onClick={() => toggleExpand("database_architect")}
                  aria-expanded={expanded.database_architect}
                  className="flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    {expanded.database_architect ? (
                      <ChevronDown className="h-4 w-4 shrink-0 text-zinc-400" />
                    ) : (
                      <ChevronRight className="h-4 w-4 shrink-0 text-zinc-400" />
                    )}
                    <div className="min-w-0">
                      <div className="type-heading truncate">
                        Database &amp; Infrastructure Architect
                      </div>
                      <div className="type-body mt-0.5 truncate text-zinc-500">
                        {db
                          ? `${db.database_choices.length} datastores, ${db.schema_design.length} schemas`
                          : "Schemas, indexes, caching, queues, and scaling"}
                      </div>
                    </div>
                  </div>
                  <StatusBadge status={dbStatus} />
                </button>

                {expanded.database_architect && db && (
                  <div className="type-body space-y-2.5 border-t border-zinc-100 px-4 py-3.5">
                    <div>
                      <div className="mb-1 font-medium text-zinc-900">Selected datastores</div>
                      <ul className="space-y-1 text-zinc-600">
                        {db.database_choices.map((d) => (
                          <li key={d.name}>
                            <span className="font-medium text-zinc-900">{d.technology}</span> —{" "}
                            {d.database_type}
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <div className="mb-1 font-medium text-zinc-900">Schemas</div>
                      <div className="font-mono text-[13px] text-zinc-600">
                        {db.schema_design.map((t) => t.name).join(", ")}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Converge Connectors */}
          <div className="hidden md:block">
            <div className="grid grid-cols-2">
              <div className="flex justify-center">
                <div className={`h-5 w-px ${connectorLineClass(reviewReached)}`} />
              </div>
              <div className="flex justify-center">
                <div className={`h-5 w-px ${connectorLineClass(reviewReached)}`} />
              </div>
            </div>
            <div className="mx-auto w-1/2 border-t border-zinc-300" />
          </div>
          <div className="mx-auto flex max-w-xl flex-col items-center">
            <div className={`h-5 w-px ${connectorLineClass(reviewReached)}`} />
          </div>

          {/* Stage 3: Architecture Reviewer */}
          <div className="mx-auto max-w-xl">
            <div className={`rounded-lg border transition-colors ${nodeCardStyle(revStatus)}`}>
              <button
                type="button"
                onClick={() => toggleExpand("architecture_reviewer")}
                aria-expanded={expanded.architecture_reviewer}
                className="flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  {expanded.architecture_reviewer ? (
                    <ChevronDown className="h-4 w-4 shrink-0 text-zinc-400" />
                  ) : (
                    <ChevronRight className="h-4 w-4 shrink-0 text-zinc-400" />
                  )}
                  <div className="min-w-0">
                    <div className="type-heading truncate">Architecture Reviewer</div>
                    {!rev && (
                      <div className="type-body mt-0.5 truncate text-zinc-500">
                        Audits security, scalability, and cross-agent consistency
                      </div>
                    )}
                  </div>
                </div>
                <StatusBadge status={rev?.approval_status ?? revStatus} />
              </button>

              {expanded.architecture_reviewer && rev && (
                <div className="type-body space-y-3 border-t border-zinc-100 px-4 py-3.5">
                  <p className="text-zinc-700">{rev.review_summary}</p>

                  {Object.keys(rev.revision_instructions).length > 0 && (
                    <div className="rounded-md border border-amber-200 bg-amber-50/50 p-3">
                      <div className="mb-1 flex items-center gap-1.5 font-medium text-amber-900">
                        <CornerUpLeft className="h-4 w-4" />
                        Revision instructions
                      </div>
                      {Object.entries(rev.revision_instructions).map(([agent, instr]) => (
                        <div key={agent} className="mt-1 text-amber-950">
                          <span className="font-mono font-medium">{agent}:</span> {instr}
                        </div>
                      ))}
                    </div>
                  )}

                  {rev.identified_issues.length > 0 && (
                    <div className="divide-y divide-zinc-100 rounded-md border border-zinc-200">
                      {rev.identified_issues.map((issue, idx) => (
                        <div key={idx} className="p-3">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-medium text-zinc-950">{issue.title}</span>
                            <StatusBadge status={issue.severity} variant="inline" />
                          </div>
                          <p className="mt-1 text-zinc-600">{issue.description}</p>
                          <p className="mt-1 text-[#2563EB]">{issue.recommendation}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {hasRevisionLoop && (
              <div className="type-body mt-2 flex items-center justify-center gap-1.5 font-medium text-[#2563EB]">
                <CornerUpLeft className="h-4 w-4" />
                <span>
                  Revision loop executed ({data.revision_count} / {data.max_revisions})
                </span>
              </div>
            )}
          </div>

          <div className="mx-auto flex max-w-xl flex-col items-center">
            <div className={`h-6 w-px ${connectorLineClass(reportReached)}`} />
          </div>

          {/* Stage 4: Final Architecture Report */}
          <div className="mx-auto max-w-xl">
            <div
              className={`flex flex-col justify-between gap-3 rounded-lg border px-4 py-3.5 sm:flex-row sm:items-center ${
                reportReached ? "border-zinc-200 bg-white" : "border-zinc-200 bg-zinc-50/80"
              }`}
            >
              <div className="flex items-center gap-2.5">
                <FileText
                  className={`h-4 w-4 ${reportReached ? "text-[#2563EB]" : "text-zinc-400"}`}
                />
                <div>
                  <div className="type-heading">Final Architecture Report</div>
                  {!reportReached && (
                    <div className="type-body text-zinc-500">
                      Pending reviewer approval
                    </div>
                  )}
                </div>
              </div>

              {reportReached ? (
                <Link
                  href={`/results/${threadId}`}
                  className="type-body inline-flex h-8 items-center gap-1 rounded-md border border-zinc-200 bg-white px-3 font-medium text-zinc-900 hover:bg-zinc-50"
                >
                  Open report <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              ) : (
                <StatusBadge status="pending" />
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Execution Log */}
      <section className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
        <div className="type-heading border-b border-zinc-200 bg-zinc-50/70 px-4 py-2.5">
          Execution log ({data.execution_log.length})
        </div>
        <div className="max-h-64 overflow-y-auto p-4 font-mono text-[13px] leading-6 text-zinc-700">
          {data.execution_log.length === 0 ? (
            <span className="text-zinc-400">Waiting for workflow events...</span>
          ) : (
            data.execution_log.map((entry, idx) => (
              <div key={idx} className="flex gap-3">
                <span className="select-none text-zinc-400">
                  {String(idx + 1).padStart(2, "0")}
                </span>
                <span>{entry}</span>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
