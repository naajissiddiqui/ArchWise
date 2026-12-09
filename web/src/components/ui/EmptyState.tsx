"use client";

import React from "react";
import Link from "next/link";
import { AlertCircle } from "lucide-react";
import { parseErrorInfo } from "@/lib/errors";

interface EmptyStateProps {
  title: string;
  description: string;
  actionLabel?: string;
  actionHref?: string;
  onAction?: () => void;
  tone?: "neutral" | "error";
}

export function EmptyState({
  title,
  description,
  actionLabel,
  actionHref,
  onAction,
  tone = "neutral",
}: EmptyStateProps) {
  const borderClass =
    tone === "error" ? "border-rose-200 bg-rose-50/40" : "border-zinc-200 bg-white";

  const errorInfo = tone === "error" ? parseErrorInfo(description, title) : null;
  const displayTitle = errorInfo ? errorInfo.title : title;
  const displayDescription = errorInfo ? errorInfo.message : description;

  return (
    <div className={`rounded-lg border p-10 text-center ${borderClass}`}>
      {tone === "error" && (
        <AlertCircle className="mx-auto mb-3 h-5 w-5 text-rose-600" />
      )}
      <h2 className="type-heading">{displayTitle}</h2>
      <p className="type-body mx-auto mt-1.5 max-w-md text-zinc-600">{displayDescription}</p>
      {errorInfo?.hint && (
        <p className="type-body mx-auto mt-1 max-w-md text-zinc-500">{errorInfo.hint}</p>
      )}
      {actionLabel && actionHref && (
        <Link
          href={actionHref}
          className="type-body mt-5 inline-flex h-9 items-center rounded-md bg-[#2563EB] px-4 font-medium text-white hover:bg-[#1D4ED8]"
        >
          {actionLabel}
        </Link>
      )}
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="type-body mt-5 inline-flex h-9 items-center rounded-md border border-zinc-200 bg-white px-4 font-medium text-zinc-800 hover:bg-zinc-50"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}
