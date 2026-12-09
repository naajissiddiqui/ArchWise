"use client";

import React, { useCallback, useEffect, useId, useRef, useState } from "react";
import {
  Check,
  Code2,
  Copy,
  Maximize2,
  Moon,
  RotateCcw,
  Scan,
  Share2,
  Sun,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";

interface MermaidDiagramProps {
  chart: string;
  title?: string;
  minHeight?: string;
  initialTheme?: "light" | "dark";
}

export function normalizeMermaidSource(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return "";

  const lines = trimmed.split(/\r?\n/);
  if (lines.length > 2) {
    return trimmed;
  }

  if (/^erDiagram\b/i.test(trimmed)) {
    let body = trimmed.replace(/^erDiagram\s+/i, "");

    body = body.replace(
      /(?:^|\s)([A-Za-z][A-Za-z0-9_]*)\s+\{([^}]*)\}/g,
      (_match, entity: string, fields: string) => {
        const tokens = fields
          .trim()
          .split(/\s{2,}/)
          .map((f) => f.trim())
          .filter(Boolean);
        const formattedFields =
          tokens.length > 0
            ? tokens.map((f) => `    ${f}`).join("\n")
            : fields
                .trim()
                .replace(
                  /\s+(uuid|string|int|integer|bigint|numeric|decimal|boolean|bool|timestamp|timestamptz|date|jsonb|text|float)\s+/gi,
                  "\n    $1 "
                )
                .trim();
        return `\n${entity} {\n${formattedFields}\n}`;
      }
    );

    body = body.replace(
      /\s*([A-Za-z][A-Za-z0-9_]*\s+[|}{o.]{2}(?:--|\.\.)[|}{o.]{2}\s+[A-Za-z][A-Za-z0-9_]*\s*:\s*[^\n]+?)(?=\s+[A-Za-z][A-Za-z0-9_]*\s+(?:[|}{o.]{2}(?:--|\.\.)|\{)|\n|$)/g,
      "\n$1"
    );

    return `erDiagram\n${body.trim()}`;
  }

  if (/^(?:flowchart|graph)\s+[A-Z]{2}\b/i.test(trimmed)) {
    return trimmed
      .replace(/^((?:flowchart|graph)\s+[A-Z]{2})\s+/i, "$1\n")
      .replace(/\s{2,}/g, "\n");
  }

  return trimmed;
}

export function MermaidDiagram({
  chart,
  title = "System diagram",
  minHeight = "440px",
  initialTheme = "light",
}: MermaidDiagramProps) {
  const rawId = useId().replace(/:/g, "");
  const [svg, setSvg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [showSource, setShowSource] = useState(false);
  const [copied, setCopied] = useState(false);
  const [themeOverride, setThemeOverride] = useState<"light" | "dark" | null>(null);
  const theme = themeOverride ?? initialTheme;
  const [fullscreen, setFullscreen] = useState(false);

  const [scale, setScale] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const dragOrigin = useRef({ x: 0, y: 0, panX: 0, panY: 0 });

  const normalizedChart = React.useMemo(() => normalizeMermaidSource(chart), [chart]);

  useEffect(() => {
    let cancelled = false;
    async function renderChart() {
      if (!normalizedChart) {
        setSvg("");
        setError("No Mermaid diagram source available.");
        return;
      }

      try {
        const mermaid = (await import("mermaid")).default;
        mermaid.initialize({
          startOnLoad: false,
          securityLevel: "loose",
          theme: "base",
          fontFamily: "var(--font-geist-sans), Inter, sans-serif",
          themeVariables:
            theme === "dark"
              ? {
                  background: "#09090b",
                  primaryColor: "#18181b",
                  primaryTextColor: "#fafafa",
                  primaryBorderColor: "#3f3f46",
                  lineColor: "#94a3b8",
                  secondaryColor: "#27272a",
                  tertiaryColor: "#18181b",
                  textColor: "#e4e4e7",
                  edgeLabelBackground: "#18181b",
                  fontSize: "14px",
                }
              : {
                  background: "#ffffff",
                  primaryColor: "#f8fafc",
                  primaryTextColor: "#09090b",
                  primaryBorderColor: "#cbd5e1",
                  lineColor: "#475569",
                  secondaryColor: "#eff6ff",
                  tertiaryColor: "#f4f4f5",
                  textColor: "#09090b",
                  edgeLabelBackground: "#ffffff",
                  fontSize: "14px",
                },
        });

        const renderId = `archwise-mermaid-${rawId}-${theme}-${Date.now()}`;
        const result = await mermaid.render(renderId, normalizedChart);
        if (!cancelled) {
          setSvg(result.svg);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setSvg("");
          setError(err instanceof Error ? err.message : "Failed to parse Mermaid syntax.");
        }
      }
    }

    renderChart();
    return () => {
      cancelled = true;
    };
  }, [normalizedChart, rawId, theme]);

  useEffect(() => {
    if (!fullscreen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setFullscreen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [fullscreen]);

  const handleFit = useCallback(() => {
    setScale(1);
    setPan({ x: 0, y: 0 });
  }, []);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(normalizedChart || chart);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failures
    }
  };

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0 || !svg) return;
    setDragging(true);
    dragOrigin.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragging) return;
    setPan({
      x: dragOrigin.current.panX + (e.clientX - dragOrigin.current.x),
      y: dragOrigin.current.panY + (e.clientY - dragOrigin.current.y),
    });
  };

  const onPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragging) return;
    setDragging(false);
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {
      // Ignore if capture already released
    }
  };

  const isDark = theme === "dark";

  const renderToolbar = (inFullscreen: boolean) => (
    <div className="no-print flex flex-wrap items-center justify-between gap-3 border-b border-zinc-200 bg-white px-4 py-3">
      <div className="flex items-center gap-2.5">
        <Share2 className="h-4 w-4 text-zinc-500" />
        <span className="type-body font-medium text-zinc-950">{title}</span>
        <span className="type-body rounded border border-zinc-200 bg-zinc-50 px-2 py-0.5 font-mono text-zinc-500">
          MERMAID
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {svg && (
          <>
            <div className="flex items-center divide-x divide-zinc-200 rounded-md border border-zinc-200 bg-white">
              <button
                type="button"
                onClick={() => setScale((s) => Math.max(0.4, +(s - 0.15).toFixed(2)))}
                className="p-1.5 text-zinc-600 hover:text-zinc-950"
                title="Zoom out"
                aria-label="Zoom out"
              >
                <ZoomOut className="h-4 w-4" />
              </button>
              <span className="type-body px-2.5 text-zinc-700">{Math.round(scale * 100)}%</span>
              <button
                type="button"
                onClick={() => setScale((s) => Math.min(2.4, +(s + 0.15).toFixed(2)))}
                className="p-1.5 text-zinc-600 hover:text-zinc-950"
                title="Zoom in"
                aria-label="Zoom in"
              >
                <ZoomIn className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={handleFit}
                className="p-1.5 text-zinc-600 hover:text-zinc-950"
                title="Fit to screen"
                aria-label="Fit to screen"
              >
                <Scan className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={handleFit}
                className="p-1.5 text-zinc-600 hover:text-zinc-950"
                title="Reset pan and zoom"
                aria-label="Reset pan and zoom"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
            </div>

            <button
              type="button"
              onClick={() => setThemeOverride(isDark ? "light" : "dark")}
              className="rounded-md border border-zinc-200 bg-white p-1.5 text-zinc-600 hover:bg-zinc-50 hover:text-zinc-950"
              title="Toggle light/dark diagram theme"
              aria-label="Toggle light/dark diagram theme"
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </>
        )}

        <button
          type="button"
          onClick={() => setShowSource((v) => !v)}
          className={`rounded-md border p-1.5 ${
            showSource
              ? "border-[#2563EB] bg-[#EFF6FF] text-[#2563EB]"
              : "border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 hover:text-zinc-950"
          }`}
          title="Toggle Mermaid source"
          aria-label="Toggle Mermaid source"
        >
          <Code2 className="h-4 w-4" />
        </button>

        <button
          type="button"
          onClick={handleCopy}
          className="rounded-md border border-zinc-200 bg-white p-1.5 text-zinc-600 hover:bg-zinc-50 hover:text-zinc-950"
          title="Copy Mermaid source"
          aria-label="Copy Mermaid source"
        >
          {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
        </button>

        {svg && (
          <button
            type="button"
            onClick={() => setFullscreen(!inFullscreen)}
            className="rounded-md border border-zinc-200 bg-white p-1.5 text-zinc-600 hover:bg-zinc-50 hover:text-zinc-950"
            title={inFullscreen ? "Exit fullscreen" : "Fullscreen"}
            aria-label={inFullscreen ? "Exit fullscreen" : "Fullscreen"}
          >
            {inFullscreen ? <X className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </button>
        )}
      </div>
    </div>
  );

  const renderCanvas = (canvasHeight: string) => (
    <div className="flex flex-col lg:flex-row">
      <div
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        style={{ minHeight: canvasHeight }}
        className={`relative flex-1 overflow-hidden select-none ${
          isDark ? "bg-zinc-950" : "bg-blueprint-grid"
        } ${svg ? (dragging ? "cursor-grabbing" : "cursor-grab") : ""}`}
      >
        {svg ? (
          <div
            className="flex h-full w-full items-center justify-center p-6"
            style={{
              minHeight: canvasHeight,
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${scale})`,
              transformOrigin: "center center",
            }}
          >
            <div
              className="mermaid-canvas flex justify-center"
              dangerouslySetInnerHTML={{ __html: svg }}
            />
          </div>
        ) : (
          <div className="p-5">
            {error && (
              <div className="type-body mb-3 rounded-md border border-amber-200 bg-amber-50/60 px-3.5 py-2.5 text-amber-900">
                Diagram preview could not be rendered from this Mermaid syntax. Showing the raw diagram source below.
              </div>
            )}
            <pre className="overflow-x-auto rounded-md border border-zinc-200 bg-zinc-50 p-4 font-mono text-[13px] leading-6 text-zinc-800">
              <code>{normalizedChart || chart}</code>
            </pre>
          </div>
        )}
      </div>

      {showSource && (
        <div className="no-print w-full border-t border-zinc-200 bg-zinc-50/70 lg:w-96 lg:border-l lg:border-t-0">
          <div className="type-body border-b border-zinc-200 px-4 py-2.5 font-medium text-zinc-700">
            Mermaid Source
          </div>
          <pre
            className="overflow-auto p-4 font-mono text-[13px] leading-6 text-zinc-800"
            style={{ maxHeight: canvasHeight }}
          >
            <code>{normalizedChart || chart}</code>
          </pre>
        </div>
      )}
    </div>
  );

  return (
    <>
      <div className="print-avoid-break overflow-hidden rounded-lg border border-zinc-200 bg-white">
        {renderToolbar(false)}
        {renderCanvas(minHeight)}
      </div>

      {fullscreen && (
        <div
          className="no-print fixed inset-0 z-50 flex flex-col bg-white"
          role="dialog"
          aria-modal="true"
          aria-label={title}
        >
          {renderToolbar(true)}
          <div className="flex-1 overflow-hidden">{renderCanvas("calc(100vh - 58px)")}</div>
        </div>
      )}
    </>
  );
}
