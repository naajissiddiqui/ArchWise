"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Plus, Search } from "lucide-react";
import { EmptyState } from "@/components/ui/EmptyState";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { archwiseApi, formatRelativeTime, isTerminalSuccessStatus } from "@/lib/api";
import type { WorkflowRunItem, WorkflowStatusResponse } from "@/types/archwise";

export default function ArchitectureReportsIndexPage() {
  const [runs, setRuns] = useState<WorkflowRunItem[]>([]);
  const [details, setDetails] = useState<Record<string, WorkflowStatusResponse>>({});
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    archwiseApi
      .listRuns(100)
      .then(async (list) => {
        if (!active) return;
        setRuns(list);

        const targetIds = list.slice(0, 12).map((r) => r.thread_id);
        const settled = await Promise.allSettled(
          targetIds.map((id) => archwiseApi.getWorkflowStatus(id))
        );
        if (!active) return;
        const map: Record<string, WorkflowStatusResponse> = {};
        settled.forEach((res) => {
          if (res.status === "fulfilled") {
            map[res.value.thread_id] = res.value;
          }
        });
        setDetails(map);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load architecture reports.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const completedOrReportable = runs.filter((r) => isTerminalSuccessStatus(r.status));
  const displayList = (completedOrReportable.length > 0 ? completedOrReportable : runs).filter(
    (r) => {
      const q = query.trim().toLowerCase();
      if (!q) return true;
      return (
        (r.project_name ?? "").toLowerCase().includes(q) ||
        r.user_input.toLowerCase().includes(q) ||
        r.thread_id.toLowerCase().includes(q)
      );
    }
  );

  return (
    <div className="space-y-7">
      <div className="flex flex-col justify-between gap-4 border-b border-zinc-200 pb-5 sm:flex-row sm:items-end">
        <div>
          <h1 className="type-title">Architecture Reports</h1>
          <p className="type-body mt-1 text-zinc-500">
            Browse generated technical architecture reports and diagrams.
          </p>
        </div>

        <Link
          href="/new"
          className="type-body inline-flex h-9 items-center gap-1.5 rounded-md bg-[#2563EB] px-4 font-medium text-white transition-colors hover:bg-[#1D4ED8]"
        >
          <Plus className="h-4 w-4" />
          New Specification
        </Link>
      </div>

      {/* Filter Bar */}
      <div className="flex items-center justify-between gap-4">
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter reports by project or thread..."
            className="type-body w-full rounded-md border border-zinc-200 bg-white py-2 pl-9 pr-3 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15"
          />
        </div>
        <span className="type-body shrink-0 text-zinc-500">
          {displayList.length} reports
        </span>
      </div>

      {error ? (
        <EmptyState
          tone="error"
          title="Unable to load reports"
          description={error}
          actionLabel="Back to Workspace"
          actionHref="/"
        />
      ) : loading ? (
        <TableSkeleton rows={5} />
      ) : displayList.length === 0 ? (
        <EmptyState
          title="No matching architecture reports"
          description="Generate a new architecture specification to inspect its full technical report."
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
                  <th className="hidden px-4 py-2.5 font-medium md:table-cell">Architecture</th>
                  <th className="hidden px-4 py-2.5 font-medium sm:table-cell">Services</th>
                  <th className="hidden px-4 py-2.5 font-medium sm:table-cell">Updated</th>
                  <th className="px-4 py-2.5 text-right font-medium" />
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {displayList.map((run) => {
                  const detail = details[run.thread_id];
                  const style = detail?.system_architecture?.architecture_style.split(" with ")[0];
                  const servicesCount = detail?.system_architecture?.services.length;

                  return (
                    <tr key={run.thread_id} className="hover:bg-zinc-50/70">
                      <td className="px-4 py-3.5">
                        <Link
                          href={`/results/${run.thread_id}`}
                          className="font-medium text-zinc-950 hover:text-[#2563EB]"
                        >
                          {run.project_name || run.user_input.slice(0, 48)}
                        </Link>
                        <div className="line-clamp-1 max-w-sm text-zinc-500">
                          {detail?.requirements_spec?.expected_scale ?? run.user_input}
                        </div>
                      </td>
                      <td className="hidden max-w-[200px] truncate px-4 py-3.5 text-zinc-600 md:table-cell">
                        {style ?? "—"}
                      </td>
                      <td className="hidden px-4 py-3.5 text-zinc-700 sm:table-cell">
                        {servicesCount !== undefined ? servicesCount : "—"}
                      </td>
                      <td className="hidden px-4 py-3.5 whitespace-nowrap text-zinc-500 sm:table-cell">
                        {formatRelativeTime(run.updated_at)}
                      </td>
                      <td className="px-4 py-3.5 text-right whitespace-nowrap">
                        <Link
                          href={`/results/${run.thread_id}`}
                          className="inline-flex items-center gap-1 font-medium text-[#2563EB] hover:text-[#1D4ED8]"
                        >
                          Open <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
