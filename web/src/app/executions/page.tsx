"use client";

import React, { useEffect, useState } from "react";
import { ExecutionView } from "@/components/ExecutionView";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { archwiseApi, formatRelativeTime } from "@/lib/api";
import type { WorkflowRunItem } from "@/types/archwise";

export default function ExecutionsIndexPage() {
  const [runs, setRuns] = useState<WorkflowRunItem[]>([]);
  const [selectedThread, setSelectedThread] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    archwiseApi
      .listRuns(30)
      .then((list) => {
        setRuns(list);
        if (list.length > 0) setSelectedThread(list[0].thread_id);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-11 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (runs.length === 0) {
    return (
      <EmptyState
        title="No agent executions yet"
        description="Submit a project brief to the multi-agent architecture workflow."
        actionLabel="New Specification"
        actionHref="/new"
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="type-body flex flex-col justify-between gap-3 rounded-lg border border-zinc-200 bg-[#FAFAFA] px-4 py-3 sm:flex-row sm:items-center">
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="run-select" className="font-medium text-zinc-700">
            Execution thread
          </label>
          <select
            id="run-select"
            value={selectedThread ?? ""}
            onChange={(e) => setSelectedThread(e.target.value)}
            className="type-body max-w-md rounded-md border border-zinc-200 bg-white px-3 py-1.5 text-zinc-900 focus:border-[#2563EB] focus:outline-none"
          >
            {runs.map((r) => (
              <option key={r.thread_id} value={r.thread_id}>
                {(r.project_name || r.user_input.slice(0, 40)) +
                  ` — ${r.status} (${formatRelativeTime(r.updated_at)})`}
              </option>
            ))}
          </select>
        </div>
      </div>

      {selectedThread && <ExecutionView key={selectedThread} threadId={selectedThread} />}
    </div>
  );
}
