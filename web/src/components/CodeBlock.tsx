"use client";

import React, { useState } from "react";
import { Check, Copy } from "lucide-react";

interface CodeBlockProps {
  code: string;
  language?: string;
  title?: string;
  maxHeight?: string;
}

export function CodeBlock({
  code,
  language = "markdown",
  title,
  maxHeight = "560px",
}: CodeBlockProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failure
    }
  };

  const lines = code.split("\n");

  return (
    <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
      <div className="flex items-center justify-between border-b border-zinc-200 bg-zinc-50/70 px-4 py-2.5">
        <span className="type-body font-medium text-zinc-900">{title ?? language}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="type-body inline-flex items-center gap-1.5 rounded-md border border-zinc-200 bg-white px-3 py-1 font-medium text-zinc-700 hover:bg-zinc-50"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-emerald-600" /> Copied
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" /> Copy
            </>
          )}
        </button>
      </div>

      <div className="overflow-auto bg-zinc-50/30 p-4 font-mono text-[13px] leading-6" style={{ maxHeight }}>
        <table className="w-full border-collapse">
          <tbody>
            {lines.map((line, idx) => {
              let lineClass = "text-zinc-800";
              if (language === "markdown") {
                if (line.startsWith("#")) lineClass = "font-semibold text-[#2563EB]";
                else if (line.startsWith("```")) lineClass = "text-zinc-400";
              }
              return (
                <tr key={idx} className="hover:bg-zinc-100/60">
                  <td className="w-10 select-none pr-4 text-right text-zinc-400">{idx + 1}</td>
                  <td className={`whitespace-pre ${lineClass}`}>{line || " "}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
