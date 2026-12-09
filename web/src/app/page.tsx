"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Plus, RefreshCw } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { TableSkeleton } from "@/components/ui/Skeleton";
import {
  archwiseApi,
  formatRelativeTime,
  isActiveStatus,
  isTerminalSuccessStatus,
} from "@/lib/api";
import type {
  ProjectResponse,
  WorkflowRunItem,
  WorkflowStatusResponse,
} from "@/types/archwise";

export default function DashboardPage() {
  const [projects, setProjects] = useState<ProjectResponse[]>([]);
  const [runs, setRuns] = useState<WorkflowRunItem[]>([]);
  const [detailsByThread, setDetailsByThread] = useState<
    Record<string, WorkflowStatusResponse>
  >({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const hydrateDetails = async (projList: ProjectResponse[]) => {
    const threadIds = Array.from(
      new Set(
        projList
          .slice(0, 10)
          .map((p) => p.latest_thread_id)
          .filter(Boolean)
      )
    ) as string[];

    if (threadIds.length === 0) return;

    const settled = await Promise.allSettled(
      threadIds.map((tid) => archwiseApi.getWorkflowStatus(tid))
    );
    const map: Record<string, WorkflowStatusResponse> = {};
    settled.forEach((res) => {
      if (res.status === "fulfilled") {
        map[res.value.thread_id] = res.value;
      }
    });
    setDetailsByThread(map);
  };

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [projData, runData] = await Promise.all([
        archwiseApi.listProjects(100),
        archwiseApi.listRuns(100),
      ]);
      setProjects(projData);
      setRuns(runData);
      await hydrateDetails(projData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspace data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    Promise.all([archwiseApi.listProjects(100), archwiseApi.listRuns(100)])
      .then(async ([projData, runData]) => {
        if (!active) return;
        setProjects(projData);
        setRuns(runData);
        setError(null);
        await hydrateDetails(projData);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load workspace data.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const totalProjects = projects.length;
  const completedDesigns = runs.filter((r) => isTerminalSuccessStatus(r.status)).length;
  const activeRuns = runs.filter(
    (r) => isActiveStatus(r.status) || r.status === "awaiting_clarification"
  ).length;

  const featuredProject = projects[0] ?? null;
  const featuredDetail = featuredProject?.latest_thread_id
    ? detailsByThread[featuredProject.latest_thread_id]
    : undefined;

  return (
    <div className="space-y-7">
      {/* Page Title & Primary Actions */}
      <div className="flex flex-col justify-between gap-4 border-b border-zinc-200 pb-5 sm:flex-row sm:items-end">
        <div>
          <h1 className="type-title">Workspace</h1>
          <p className="type-body mt-1 text-zinc-500">
            Manage architecture specifications, multi-agent runs, and technical reports.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button variant="secondary" onClick={loadData} disabled={loading}>
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Link
            href="/new"
            className="type-body inline-flex h-9 items-center gap-1.5 rounded-md bg-[#2563EB] px-4 font-medium text-white transition-colors hover:bg-[#1D4ED8]"
          >
            <Plus className="h-4 w-4" />
            New Specification
          </Link>
        </div>
      </div>

      {/* Compact Segmented Summary Bar */}
      <div className="grid grid-cols-2 divide-y divide-zinc-200 overflow-hidden rounded-lg border border-zinc-200 bg-white sm:grid-cols-4 sm:divide-x sm:divide-y-0">
        <div className="px-4 py-3">
          <div className="type-body text-zinc-500">Projects</div>
          <div className="type-heading mt-0.5">{loading ? "—" : totalProjects}</div>
        </div>
        <div className="px-4 py-3">
          <div className="type-body text-zinc-500">Completed designs</div>
          <div className="type-heading mt-0.5">{loading ? "—" : completedDesigns}</div>
        </div>
        <div className="px-4 py-3">
          <div className="type-body text-zinc-500">Executions</div>
          <div className="type-heading mt-0.5">{loading ? "—" : runs.length}</div>
        </div>
        <div className="px-4 py-3">
          <div className="type-body text-zinc-500">Pending / active</div>
          <div className="type-heading mt-0.5">{loading ? "—" : activeRuns}</div>
        </div>
      </div>

      {error && (
        <EmptyState
          tone="error"
          title="Unable to reach backend workspace"
          description={error}
          actionLabel="Retry"
          onAction={loadData}
        />
      )}

      {!error && (
        <div className="space-y-6">
          {!loading && featuredProject && (
              <section className="rounded-lg border border-zinc-200 bg-[#FAFAFA] p-5">
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div className="min-w-0">
                    <div className="type-body text-zinc-500">
                      Latest project · {formatRelativeTime(featuredProject.updated_at)}
                    </div>
                    <h2 className="type-heading mt-1 truncate">{featuredProject.project_name}</h2>
                    <p className="type-body mt-1 line-clamp-2 text-zinc-600">
                      {featuredProject.description}
                    </p>
                  </div>
                  <div className="shrink-0">
                    <StatusBadge status={featuredProject.latest_status ?? "created"} />
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-4 border-t border-zinc-200 pt-4 sm:grid-cols-4">
                  <div>
                    <div className="type-body text-zinc-500">Architecture</div>
                    <div className="type-body mt-0.5 truncate font-medium text-zinc-950">
                      {featuredDetail?.system_architecture?.architecture_style.split(" with ")[0] ??
                        "—"}
                    </div>
                  </div>
                  <div>
                    <div className="type-body text-zinc-500">Services</div>
                    <div className="type-body mt-0.5 font-medium text-zinc-950">
                      {featuredDetail?.system_architecture
                        ? featuredDetail.system_architecture.services.length
                        : "—"}
                    </div>
                  </div>
                  <div>
                    <div className="type-body text-zinc-500">Review score</div>
                    <div className="type-body mt-0.5 font-medium text-zinc-950">
                      {featuredDetail?.reviewer_feedback
                        ? `${featuredDetail.reviewer_feedback.overall_score} / 100`
                        : "—"}
                    </div>
                  </div>
                  <div className="flex items-end justify-start sm:justify-end">
                    {featuredProject.latest_thread_id && (
                      <div className="type-body flex items-center gap-3">
                        <Link
                          href={`/executions/${featuredProject.latest_thread_id}`}
                          className="font-medium text-zinc-600 hover:text-zinc-950"
                        >
                          Execution
                        </Link>
                        {isTerminalSuccessStatus(featuredProject.latest_status) && (
                          <Link
                            href={`/results/${featuredProject.latest_thread_id}`}
                            className="inline-flex items-center gap-1 font-medium text-[#2563EB] hover:text-[#1D4ED8]"
                          >
                            Report <ArrowRight className="h-3.5 w-3.5" />
                          </Link>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </section>
            )}

            {/* Projects Table */}
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="type-heading">Recent projects</h2>
                <span className="type-body text-zinc-500">{projects.length} total</span>
              </div>

              {loading ? (
                <TableSkeleton rows={5} />
              ) : projects.length === 0 ? (
                <EmptyState
                  title="No architecture projects yet"
                  description="Create a specification to run the four-agent LangGraph architecture pipeline."
                  actionLabel="New Specification"
                  actionHref="/new"
                />
              ) : (
                <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
                  <div className="overflow-x-auto">
                    <table className="type-body w-full text-left">
                      <thead className="border-b border-zinc-200 bg-zinc-50/70 text-zinc-500">
                        <tr>
                          <th className="px-4 py-2.5 font-medium">Project</th>
                          <th className="hidden px-4 py-2.5 font-medium md:table-cell">
                            Architecture
                          </th>
                          <th className="hidden px-4 py-2.5 font-medium sm:table-cell">Services</th>
                          <th className="px-4 py-2.5 font-medium">Status</th>
                          <th className="px-4 py-2.5 text-right font-medium">Updated</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100">
                        {projects.slice(0, 10).map((proj) => {
                          const detail = proj.latest_thread_id
                            ? detailsByThread[proj.latest_thread_id]
                            : undefined;
                          const archStyle =
                            detail?.system_architecture?.architecture_style.split(" with ")[0];
                          const svcCount = detail?.system_architecture?.services.length;
                          const targetHref = proj.latest_thread_id
                            ? isTerminalSuccessStatus(proj.latest_status)
                              ? `/results/${proj.latest_thread_id}`
                              : `/executions/${proj.latest_thread_id}`
                            : "/new";

                          return (
                            <tr key={proj.project_id} className="hover:bg-zinc-50/70">
                              <td className="px-4 py-3">
                                <Link
                                  href={targetHref}
                                  className="font-medium text-zinc-950 hover:text-[#2563EB]"
                                >
                                  {proj.project_name}
                                </Link>
                                <div className="line-clamp-1 max-w-sm text-zinc-500">
                                  {proj.expected_scale ?? proj.description}
                                </div>
                              </td>
                              <td className="hidden max-w-[180px] truncate px-4 py-3 text-zinc-600 md:table-cell">
                                {archStyle ?? "—"}
                              </td>
                              <td className="hidden px-4 py-3 text-zinc-700 sm:table-cell">
                                {svcCount !== undefined ? svcCount : "—"}
                              </td>
                              <td className="px-4 py-3 whitespace-nowrap">
                                <StatusBadge status={proj.latest_status ?? "created"} />
                              </td>
                              <td className="px-4 py-3 text-right whitespace-nowrap text-zinc-500">
                                {formatRelativeTime(proj.updated_at)}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>
        </div>
      )}
    </div>
  );
}
