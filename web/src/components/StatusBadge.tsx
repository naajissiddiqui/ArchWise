"use client";

import React from "react";

const BADGE_STYLES: Record<string, string> = {
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  completed_with_warnings: "bg-amber-50 text-amber-800 border-amber-200",
  awaiting_clarification: "bg-amber-50 text-amber-800 border-amber-200",
  running: "bg-blue-50 text-blue-700 border-blue-200",
  analyzing_requirements: "bg-blue-50 text-blue-700 border-blue-200",
  designing: "bg-blue-50 text-blue-700 border-blue-200",
  reviewing: "bg-blue-50 text-blue-700 border-blue-200",
  revising: "bg-blue-50 text-blue-700 border-blue-200",
  failed: "bg-rose-50 text-rose-700 border-rose-200",
  rejected: "bg-rose-50 text-rose-700 border-rose-200",
  critical: "bg-rose-50 text-rose-700 border-rose-200",
  high: "bg-orange-50 text-orange-700 border-orange-200",
  medium: "bg-amber-50 text-amber-800 border-amber-200",
  low: "bg-zinc-100 text-zinc-700 border-zinc-200",
  none: "bg-zinc-100 text-zinc-600 border-zinc-200",
  pending: "bg-zinc-50 text-zinc-600 border-zinc-200",
  created: "bg-zinc-50 text-zinc-600 border-zinc-200",
};

const DOT_STYLES: Record<string, string> = {
  completed: "bg-emerald-500",
  approved: "bg-emerald-500",
  completed_with_warnings: "bg-amber-500",
  awaiting_clarification: "bg-amber-500",
  running: "bg-[#2563EB]",
  analyzing_requirements: "bg-[#2563EB]",
  designing: "bg-[#2563EB]",
  reviewing: "bg-[#2563EB]",
  revising: "bg-[#2563EB]",
  failed: "bg-rose-500",
  rejected: "bg-rose-500",
  critical: "bg-rose-500",
  high: "bg-orange-500",
  medium: "bg-amber-500",
  low: "bg-zinc-400",
  none: "bg-zinc-400",
  pending: "bg-zinc-400",
  created: "bg-zinc-400",
};

export function StatusBadge({
  status,
  label,
  variant = "pill",
}: {
  status: string;
  label?: string;
  variant?: "pill" | "inline";
}) {
  const key = status.toLowerCase();
  const dotClass = DOT_STYLES[key] ?? "bg-zinc-400";
  const text = label ?? status.replace(/_/g, " ");

  if (variant === "inline") {
    return (
      <span className="type-body inline-flex items-center gap-2 font-medium capitalize text-zinc-700">
        <span className={`h-2 w-2 shrink-0 rounded-full ${dotClass}`} />
        {text}
      </span>
    );
  }

  const badgeClass = BADGE_STYLES[key] ?? "bg-zinc-100 text-zinc-700 border-zinc-200";
  return (
    <span
      className={`type-body inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 font-medium capitalize ${badgeClass}`}
    >
      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dotClass}`} />
      {text}
    </span>
  );
}
