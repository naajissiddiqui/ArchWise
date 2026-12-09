"use client";

import React, { useState } from "react";
import { AlertCircle, ChevronDown, ChevronRight, RefreshCw } from "lucide-react";
import { parseErrorInfo } from "@/lib/errors";

interface ErrorAlertProps {
  error: unknown;
  title?: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}

export function ErrorAlert({
  error,
  title,
  onRetry,
  retryLabel = "Retry",
  className = "",
}: ErrorAlertProps) {
  const [showDetails, setShowDetails] = useState(false);
  const info = parseErrorInfo(error, title);

  return (
    <div
      role="alert"
      className={`rounded-lg border border-rose-200 bg-rose-50/40 p-4 ${className}`}
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="type-heading text-zinc-950">{info.title}</h3>
              {info.code && (
                <span className="rounded border border-rose-200 bg-white px-2 py-0.5 font-mono text-[12px] text-rose-700">
                  {info.code}
                </span>
              )}
            </div>

            {onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="type-body inline-flex h-8 items-center gap-1.5 rounded-md border border-zinc-200 bg-white px-3 font-medium text-zinc-800 hover:bg-zinc-50"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                {retryLabel}
              </button>
            )}
          </div>

          <p className="type-body text-zinc-700">{info.message}</p>

          {info.hint && (
            <p className="type-body text-zinc-500">{info.hint}</p>
          )}

          {info.details && (
            <div className="pt-1">
              <button
                type="button"
                onClick={() => setShowDetails((v) => !v)}
                className="type-body inline-flex items-center gap-1 text-zinc-500 hover:text-zinc-900"
              >
                {showDetails ? (
                  <ChevronDown className="h-3.5 w-3.5" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5" />
                )}
                Technical details
              </button>
              {showDetails && (
                <pre className="mt-2 overflow-x-auto whitespace-pre-wrap break-words rounded-md border border-rose-200/80 bg-white p-3 font-mono text-[12px] leading-5 text-zinc-600">
                  {info.details}
                </pre>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
