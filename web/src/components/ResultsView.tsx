"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  Check,
  Code2,
  Copy,
  Database,
  Download,
  FileText,
  Layers,
  List,
  Printer,
  Zap,
} from "lucide-react";
import { CodeBlock } from "@/components/CodeBlock";
import { MermaidDiagram } from "@/components/MermaidDiagram";
import { StatusBadge } from "@/components/StatusBadge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { archwiseApi } from "@/lib/api";
import type { ReportResponse, WorkflowStatusResponse } from "@/types/archwise";

interface ResultsViewProps {
  threadId: string;
}

const TOC_ITEMS = [
  { id: "sec-executive", label: "Executive summary" },
  { id: "sec-requirements", label: "Requirements" },
  { id: "sec-system", label: "System architecture" },
  { id: "sec-services", label: "Services & APIs" },
  { id: "sec-database", label: "Database design" },
  { id: "sec-infrastructure", label: "Infrastructure & scaling" },
  { id: "sec-security", label: "Security & reliability" },
];

function summarizeProcessing(
  patterns: { protocol: string; pattern: string }[],
  messaging: string
): string {
  const protocols = Array.from(new Set(patterns.map((p) => p.protocol))).slice(0, 3);
  if (protocols.length > 0) return protocols.join(" · ");
  if (messaging) return messaging.split(".")[0].slice(0, 48);
  return "Sync & async flows";
}

export function ResultsView({ threadId }: ResultsViewProps) {
  const [data, setData] = useState<WorkflowStatusResponse | null>(null);
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [viewMode, setViewMode] = useState<"report" | "markdown">("report");
  const [activeSection, setActiveSection] = useState<string>("sec-executive");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const [defaultDiagramTheme, setDefaultDiagramTheme] = useState<"light" | "dark">("light");
  const exportRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (exportRef.current && !exportRef.current.contains(e.target as Node)) {
        setExportMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  useEffect(() => {
    let active = true;
    archwiseApi
      .getWorkflowStatus(threadId)
      .then(async (statusData) => {
        if (!active) return;
        setData(statusData);
        try {
          const saved = window.localStorage.getItem("archwise_diagram_theme");
          if (saved === "dark" || saved === "light") setDefaultDiagramTheme(saved);
        } catch {
          // Ignore storage failures
        }
        if (statusData.final_report) {
          try {
            const rep = await archwiseApi.getReport(threadId);
            if (active) setReport(rep);
          } catch {
            // Fallback handled via statusData.final_report
          }
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load architecture report.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [threadId]);

  useEffect(() => {
    if (viewMode !== "report" || !data?.system_architecture) return;

    const updateActiveSection = () => {
      const scrollBottom = window.innerHeight + window.scrollY;
      const docHeight = document.documentElement.scrollHeight;
      if (docHeight > 0 && scrollBottom >= docHeight - 24) {
        setActiveSection(TOC_ITEMS[TOC_ITEMS.length - 1].id);
        return;
      }

      let current = TOC_ITEMS[0].id;
      for (const item of TOC_ITEMS) {
        const el = document.getElementById(item.id);
        if (!el) continue;
        if (el.getBoundingClientRect().top <= 160) {
          current = item.id;
        }
      }
      setActiveSection(current);
    };

    const raf = window.requestAnimationFrame(updateActiveSection);
    window.addEventListener("scroll", updateActiveSection, { passive: true });
    window.addEventListener("resize", updateActiveSection, { passive: true });

    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener("scroll", updateActiveSection);
      window.removeEventListener("resize", updateActiveSection);
    };
  }, [data, viewMode]);

  const securityFindings = useMemo(() => {
    const issues = data?.reviewer_feedback?.identified_issues ?? [];
    return issues.filter((i) => i.category.toLowerCase().includes("security"));
  }, [data]);

  if (loading) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-10 w-80 max-w-full" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-[440px] w-full" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <EmptyState
        tone="error"
        title="Unable to load architecture report"
        description={error ?? "Workflow thread not found."}
        actionLabel="Back to Architecture Reports"
        actionHref="/results"
      />
    );
  }

  const req = data.requirements_spec;
  const sys = data.system_architecture;
  const db = data.database_infra_design;
  const markdownContent = report?.report_markdown ?? data.final_report ?? "";

  if (!req || !sys || !db) {
    return (
      <EmptyState
        title="Architecture report is not ready yet"
        description={`This workflow is currently in state "${data.execution_status}".`}
        actionLabel="Inspect Execution"
        actionHref={`/executions/${threadId}`}
      />
    );
  }

  const handleDownloadMarkdown = () => {
    if (!markdownContent) return;
    const blob = new Blob([markdownContent], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const slug = req.project_name.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    a.href = url;
    a.download = `${slug}_architecture_report.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    setExportMenuOpen(false);
  };

  const handleExportPdf = () => {
    setExportMenuOpen(false);
    setTimeout(() => window.print(), 50);
  };

  const handleCopyMarkdown = async () => {
    if (!markdownContent) return;
    try {
      await navigator.clipboard.writeText(markdownContent);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failure
    }
  };

  const shortArchStyle = sys.architecture_style.split(" with ")[0];
  const dataStrategySummary =
    db.database_choices
      .slice(0, 3)
      .map((d) => d.technology.split(" ")[0])
      .join(" + ") || "Managed storage";
  const processingSummary = summarizeProcessing(
    sys.communication_patterns,
    db.messaging_strategy
  );

  const securityConstraints = req.constraints.filter((c) =>
    /tls|encrypt|pci|hipaa|soc|gdpr|auth|oauth|jwt|rbac|audit|compliance|security|key|mfa/i.test(
      c
    )
  );
  const securityNfrs = req.non_functional_requirements.filter((n) =>
    /tls|encrypt|pci|hipaa|soc|gdpr|auth|oauth|jwt|rbac|audit|compliance|security|zero/i.test(
      n
    )
  );

  return (
    <div className="space-y-6" data-default-diagram-theme={defaultDiagramTheme}>
      {/* FIGMA REPORT HEADER */}
      <header className="space-y-5">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div className="min-w-0">
            <div className="type-body inline-flex items-center gap-1.5 font-medium uppercase tracking-wider text-[#2563EB]">
              <FileText className="h-3.5 w-3.5" />
              <span>Architecture report</span>
            </div>
            <h1 className="type-title mt-1.5">{req.project_name}</h1>
            <p className="type-body mt-1 max-w-3xl text-zinc-500">{shortArchStyle}</p>
          </div>

          <div className="no-print flex shrink-0 items-center gap-2.5">
            <Button variant="secondary" onClick={handleCopyMarkdown} disabled={!markdownContent}>
              {copied ? (
                <>
                  <Check className="h-4 w-4 text-emerald-600" /> Copied
                </>
              ) : (
                <>
                  <Copy className="h-4 w-4" /> Copy
                </>
              )}
            </Button>

            <div className="relative" ref={exportRef}>
              <Button
                variant="primary"
                onClick={() => setExportMenuOpen((v) => !v)}
                disabled={!markdownContent}
              >
                <Download className="h-4 w-4" /> Export report
              </Button>

              {exportMenuOpen && (
                <div className="type-body absolute right-0 z-30 mt-1.5 w-48 overflow-hidden rounded-lg border border-zinc-200 bg-white shadow-sm">
                  <button
                    type="button"
                    onClick={handleDownloadMarkdown}
                    className="flex w-full items-center gap-2 px-3.5 py-2.5 text-left text-zinc-800 hover:bg-zinc-50"
                  >
                    <Download className="h-4 w-4 text-zinc-500" />
                    Download Markdown
                  </button>
                  <button
                    type="button"
                    onClick={handleExportPdf}
                    className="flex w-full items-center gap-2 border-t border-zinc-100 px-3.5 py-2.5 text-left text-zinc-800 hover:bg-zinc-50"
                  >
                    <Printer className="h-4 w-4 text-zinc-500" />
                    Export PDF
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Report / Markdown Source Sub-Nav Bar */}
        <div className="no-print flex flex-wrap items-center justify-between gap-3 border-b border-zinc-200">
          <div className="flex items-center gap-6">
            <button
              type="button"
              onClick={() => setViewMode("report")}
              className={`type-body inline-flex items-center gap-2 border-b-2 pb-3 font-medium transition-colors ${
                viewMode === "report"
                  ? "border-[#2563EB] text-[#2563EB]"
                  : "border-transparent text-zinc-600 hover:text-zinc-950"
              }`}
            >
              <FileText className="h-4 w-4" />
              Report
            </button>
            <button
              type="button"
              onClick={() => setViewMode("markdown")}
              className={`type-body inline-flex items-center gap-2 border-b-2 pb-3 font-medium transition-colors ${
                viewMode === "markdown"
                  ? "border-[#2563EB] text-[#2563EB]"
                  : "border-transparent text-zinc-600 hover:text-zinc-950"
              }`}
            >
              <Code2 className="h-4 w-4" />
              Markdown source
            </button>
          </div>

          <Link
            href={`/executions/${threadId}`}
            className="type-body inline-flex items-center gap-1.5 pb-3 font-medium text-zinc-600 hover:text-zinc-950"
          >
            <Activity className="h-4 w-4 text-zinc-400" />
            <span>View execution</span>
            <ArrowUpRight className="h-3.5 w-3.5 text-zinc-400" />
          </Link>
        </div>
      </header>

      {/* MARKDOWN SOURCE VIEW */}
      {viewMode === "markdown" ? (
        <div className="space-y-4">
          {markdownContent ? (
            <CodeBlock
              code={markdownContent}
              language="markdown"
              title={`${req.project_name.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.md`}
              maxHeight="72vh"
            />
          ) : (
            <EmptyState
              title="Markdown source unavailable"
              description="The final Markdown report has not been persisted yet."
            />
          )}
        </div>
      ) : (
        <>
          {/* Mobile Section Jump Strip */}
          <div className="no-print flex gap-2 overflow-x-auto border-b border-zinc-200 pb-3 lg:hidden">
            {TOC_ITEMS.map((item) => (
              <a
                key={item.id}
                href={`#${item.id}`}
                onClick={() => setActiveSection(item.id)}
                className={`type-body shrink-0 rounded-md px-3 py-1 font-medium ${
                  activeSection === item.id
                    ? "bg-[#EFF6FF] text-[#2563EB]"
                    : "text-zinc-600 hover:bg-zinc-100"
                }`}
              >
                {item.label}
              </a>
            ))}
          </div>

          {/* TWO-COLUMN REPORT BODY: MAIN CONTENT + RIGHT STICKY TOC */}
          <div className="flex flex-col gap-10 lg:flex-row">
            {/* Main Content */}
            <div className="min-w-0 flex-1 space-y-10">
              {/* Executive Summary */}
              <section id="sec-executive" className="scroll-mt-20 space-y-4">
                <h2 className="type-heading">Executive summary</h2>
                <p className="type-body text-zinc-600">{req.project_description}</p>

                {/* 3-Column Figma Summary Strip */}
                <div className="grid grid-cols-1 divide-y divide-zinc-200 overflow-hidden rounded-lg border border-zinc-200 bg-white md:grid-cols-3 md:divide-x md:divide-y-0">
                  <div className="flex items-start gap-3 p-4">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-zinc-200 bg-[#EFF6FF]">
                      <Layers className="h-4 w-4 text-[#2563EB]" />
                    </div>
                    <div className="min-w-0">
                      <div className="type-body text-zinc-500">Architecture</div>
                      <div className="type-body truncate font-medium text-zinc-950">
                        {shortArchStyle}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-start gap-3 p-4">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-zinc-200 bg-[#EFF6FF]">
                      <Zap className="h-4 w-4 text-[#2563EB]" />
                    </div>
                    <div className="min-w-0">
                      <div className="type-body text-zinc-500">Processing</div>
                      <div className="type-body truncate font-medium text-zinc-950">
                        {processingSummary}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-start gap-3 p-4">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-zinc-200 bg-[#EFF6FF]">
                      <Database className="h-4 w-4 text-[#2563EB]" />
                    </div>
                    <div className="min-w-0">
                      <div className="type-body text-zinc-500">Data strategy</div>
                      <div className="type-body truncate font-medium text-zinc-950">
                        {dataStrategySummary}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Rationale, Stack, and Trade-offs */}
                <div className="grid grid-cols-1 gap-6 border-t border-zinc-200 pt-4 md:grid-cols-2">
                  <div>
                    <h3 className="type-heading mb-2">Design rationale &amp; trade-offs</h3>
                    <p className="type-body text-zinc-600">{sys.design_rationale}</p>
                    <ul className="type-body mt-2.5 space-y-1.5 text-zinc-600">
                      {sys.trade_offs.map((t, idx) => (
                        <li key={idx}>• {t}</li>
                      ))}
                    </ul>
                  </div>

                  <div>
                    <h3 className="type-heading mb-2">Technology stack</h3>
                    <div className="divide-y divide-zinc-100 rounded-lg border border-zinc-200 bg-white">
                      {Object.entries(sys.technology_recommendations).map(([layer, tech]) => (
                        <div
                          key={layer}
                          className="type-body flex items-baseline justify-between gap-4 px-4 py-2.5"
                        >
                          <span className="text-zinc-500">{layer}</span>
                          <span className="text-right font-medium text-zinc-950">{tech}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </section>

              {/* Requirements */}
              <section id="sec-requirements" className="scroll-mt-20 space-y-4">
                <div className="border-b border-zinc-200 pb-2">
                  <h2 className="type-heading">Requirements</h2>
                  <p className="type-body text-zinc-500">
                    Functional capabilities, quality attributes, roles, and operational constraints.
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                  <div>
                    <h3 className="type-heading mb-2">
                      Functional ({req.functional_requirements.length})
                    </h3>
                    <ol className="type-body space-y-1.5 text-zinc-700">
                      {req.functional_requirements.map((item, idx) => (
                        <li key={idx} className="flex gap-2">
                          <span className="font-medium text-zinc-400">{idx + 1}.</span>
                          <span>{item}</span>
                        </li>
                      ))}
                    </ol>
                  </div>

                  <div>
                    <h3 className="type-heading mb-2">
                      Non-functional ({req.non_functional_requirements.length})
                    </h3>
                    <ul className="type-body space-y-1.5 text-zinc-700">
                      {req.non_functional_requirements.map((item, idx) => (
                        <li key={idx}>• {item}</li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="type-body grid grid-cols-1 gap-6 border-t border-zinc-200 pt-4 md:grid-cols-3">
                  <div>
                    <div className="mb-1.5 font-medium text-zinc-950">User roles</div>
                    <ul className="space-y-1 text-zinc-600">
                      {req.user_roles.map((r) => (
                        <li key={r}>• {r}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <div className="mb-1.5 font-medium text-zinc-950">Constraints</div>
                    <ul className="space-y-1 text-zinc-600">
                      {req.constraints.map((c, idx) => (
                        <li key={idx}>• {c}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <div className="mb-1.5 font-medium text-zinc-950">Assumptions</div>
                    <ul className="space-y-1 text-zinc-600">
                      {req.assumptions.map((a, idx) => (
                        <li key={idx}>• {a}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </section>

              {/* System Architecture */}
              <section id="sec-system" className="scroll-mt-20 space-y-4">
                <div>
                  <h2 className="type-heading">System architecture</h2>
                  <p className="type-body text-zinc-500">
                    Service boundaries, request flow, and asynchronous messaging.
                  </p>
                </div>

                <MermaidDiagram
                  chart={report?.system_diagram_mermaid ?? sys.architecture_diagram}
                  title="System diagram"
                  minHeight="480px"
                  initialTheme={defaultDiagramTheme}
                />
              </section>

              {/* Services & APIs */}
              <section id="sec-services" className="scroll-mt-20 space-y-5">
                <div className="border-b border-zinc-200 pb-2">
                  <h2 className="type-heading">Services &amp; APIs</h2>
                  <p className="type-body text-zinc-500">
                    Bounded service responsibilities, internal communication flows, and API contracts.
                  </p>
                </div>

                <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
                  <div className="overflow-x-auto">
                    <table className="type-body w-full text-left">
                      <thead className="border-b border-zinc-200 bg-zinc-50/70 text-zinc-500">
                        <tr>
                          <th className="px-4 py-2.5 font-medium">Service</th>
                          <th className="px-4 py-2.5 font-medium">Responsibility</th>
                          <th className="px-4 py-2.5 font-medium">Owned data</th>
                          <th className="px-4 py-2.5 font-medium">Dependencies</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100">
                        {sys.services.map((svc) => (
                          <tr key={svc.name} className="align-top">
                            <td className="px-4 py-3 font-medium text-zinc-950 whitespace-nowrap">
                              {svc.name}
                            </td>
                            <td className="px-4 py-3 text-zinc-600">{svc.responsibility}</td>
                            <td className="px-4 py-3 text-zinc-700">
                              {svc.owned_data.join(", ") || "—"}
                            </td>
                            <td className="px-4 py-3 text-zinc-500">
                              {svc.dependencies.join(", ") || "None"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
                  <div className="type-heading border-b border-zinc-200 bg-zinc-50/70 px-4 py-2.5">
                    Communication patterns
                  </div>
                  <div className="overflow-x-auto">
                    <table className="type-body w-full text-left">
                      <thead className="border-b border-zinc-200 bg-zinc-50/40 text-zinc-500">
                        <tr>
                          <th className="px-4 py-2.5 font-medium">Flow</th>
                          <th className="px-4 py-2.5 font-medium">Protocol</th>
                          <th className="px-4 py-2.5 font-medium">Pattern</th>
                          <th className="px-4 py-2.5 font-medium">Purpose</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100">
                        {sys.communication_patterns.map((cp, idx) => (
                          <tr key={idx}>
                            <td className="px-4 py-2.5 font-medium text-zinc-950 whitespace-nowrap">
                              {cp.source} → {cp.target}
                            </td>
                            <td className="px-4 py-2.5 font-medium text-[#2563EB]">{cp.protocol}</td>
                            <td className="px-4 py-2.5 text-zinc-600">{cp.pattern}</td>
                            <td className="px-4 py-2.5 text-zinc-600">{cp.description}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
                  <div className="type-heading border-b border-zinc-200 bg-zinc-50/70 px-4 py-2.5">
                    API contracts
                  </div>
                  <div className="overflow-x-auto">
                    <table className="type-body w-full text-left">
                      <thead className="border-b border-zinc-200 bg-zinc-50/40 text-zinc-500">
                        <tr>
                          <th className="px-4 py-2.5 font-medium">Service</th>
                          <th className="px-4 py-2.5 font-medium">Protocol</th>
                          <th className="px-4 py-2.5 font-medium">Endpoint / topic</th>
                          <th className="px-4 py-2.5 font-medium">Purpose</th>
                          <th className="px-4 py-2.5 font-medium">Auth</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100">
                        {sys.api_design.map((ep, idx) => (
                          <tr key={idx}>
                            <td className="px-4 py-2.5 font-medium text-zinc-950">{ep.service}</td>
                            <td className="px-4 py-2.5 text-zinc-600">{ep.protocol}</td>
                            <td className="px-4 py-2.5 font-mono text-[13px] text-[#2563EB]">
                              {ep.endpoint_or_topic}
                            </td>
                            <td className="px-4 py-2.5 text-zinc-600">{ep.purpose}</td>
                            <td className="px-4 py-2.5 text-zinc-600">
                              {ep.auth_required ? "Required" : "Public"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </section>

              {/* Database Design */}
              <section id="sec-database" className="scroll-mt-20 space-y-5">
                <div className="border-b border-zinc-200 pb-2">
                  <h2 className="type-heading">Database design</h2>
                  <p className="type-body text-zinc-500">
                    Entity relationships, datastore choices, schemas, and indexing strategy.
                  </p>
                </div>

                <MermaidDiagram
                  chart={report?.er_diagram_mermaid ?? db.entity_relationship_diagram}
                  title="Entity-relationship diagram"
                  minHeight="400px"
                  initialTheme={defaultDiagramTheme}
                />

                <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
                  <div className="overflow-x-auto">
                    <table className="type-body w-full text-left">
                      <thead className="border-b border-zinc-200 bg-zinc-50/70 text-zinc-500">
                        <tr>
                          <th className="px-4 py-2.5 font-medium">Datastore</th>
                          <th className="px-4 py-2.5 font-medium">Engine</th>
                          <th className="px-4 py-2.5 font-medium">Type</th>
                          <th className="px-4 py-2.5 font-medium">Purpose &amp; justification</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100">
                        {db.database_choices.map((choice) => (
                          <tr key={choice.name} className="align-top">
                            <td className="px-4 py-3 font-medium text-zinc-950 whitespace-nowrap">
                              {choice.name}
                            </td>
                            <td className="px-4 py-3 font-medium text-[#2563EB] whitespace-nowrap">
                              {choice.technology}
                            </td>
                            <td className="px-4 py-3 text-zinc-600 whitespace-nowrap">
                              {choice.database_type}
                            </td>
                            <td className="px-4 py-3 text-zinc-600">
                              <div className="text-zinc-900">{choice.purpose}</div>
                              <div className="mt-1 text-zinc-500">{choice.justification}</div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </section>

              {/* Infrastructure & Scaling */}
              <section id="sec-infrastructure" className="scroll-mt-20 space-y-5">
                <div className="border-b border-zinc-200 pb-2">
                  <h2 className="type-heading">Infrastructure &amp; scaling</h2>
                </div>

                <div className="type-body grid grid-cols-1 gap-6 md:grid-cols-2">
                  <div>
                    <h3 className="type-heading mb-1.5">Deployment topology</h3>
                    <p className="text-zinc-600">{db.deployment_architecture}</p>
                  </div>
                  <div>
                    <h3 className="type-heading mb-1.5">Scaling strategy</h3>
                    <p className="text-zinc-600">{db.scaling_strategy}</p>
                  </div>
                  <div>
                    <h3 className="type-heading mb-1.5">Caching strategy</h3>
                    <p className="text-zinc-600">{db.caching_strategy}</p>
                  </div>
                  <div>
                    <h3 className="type-heading mb-1.5">Messaging &amp; event streaming</h3>
                    <p className="text-zinc-600">{db.messaging_strategy}</p>
                  </div>
                </div>

                <div className="border-t border-zinc-200 pt-4">
                  <h3 className="type-heading mb-2">Infrastructure components</h3>
                  <ul className="type-body grid grid-cols-1 gap-1.5 text-zinc-700 sm:grid-cols-2">
                    {db.infrastructure_components.map((c, idx) => (
                      <li key={idx}>• {c}</li>
                    ))}
                  </ul>
                </div>
              </section>

              {/* Security & Reliability */}
              <section id="sec-security" className="scroll-mt-20 space-y-5">
                <div className="border-b border-zinc-200 pb-2">
                  <h2 className="type-heading">Security &amp; reliability</h2>
                </div>

                <div className="type-body grid grid-cols-1 gap-6 md:grid-cols-2">
                  <div>
                    <h3 className="type-heading mb-1.5">Edge, gateway &amp; identity</h3>
                    <p className="text-zinc-600">
                      {sys.api_gateway_and_auth ||
                        "TLS termination, JWT validation, and RBAC enforcement."}
                    </p>
                  </div>
                  <div>
                    <h3 className="type-heading mb-1.5">Backup, failover &amp; fault tolerance</h3>
                    <p className="text-zinc-600">{db.reliability_considerations}</p>
                  </div>
                </div>

                {(securityConstraints.length > 0 || securityNfrs.length > 0) && (
                  <div className="type-body grid grid-cols-1 gap-6 border-t border-zinc-200 pt-4 md:grid-cols-2">
                    {securityConstraints.length > 0 && (
                      <div>
                        <h3 className="type-heading mb-1.5">Compliance controls</h3>
                        <ul className="space-y-1 text-zinc-600">
                          {securityConstraints.map((item, idx) => (
                            <li key={idx}>• {item}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {securityNfrs.length > 0 && (
                      <div>
                        <h3 className="type-heading mb-1.5">Security targets</h3>
                        <ul className="space-y-1 text-zinc-600">
                          {securityNfrs.map((item, idx) => (
                            <li key={idx}>• {item}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}

                {securityFindings.length > 0 && (
                  <div className="divide-y divide-zinc-200 rounded-lg border border-zinc-200 bg-white">
                    {securityFindings.map((issue, idx) => (
                      <div key={idx} className="type-body p-4">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-zinc-950">{issue.title}</span>
                          <StatusBadge status={issue.severity} />
                        </div>
                        <p className="mt-1 text-zinc-600">{issue.description}</p>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </div>

            {/* RIGHT-SIDE STICKY TABLE OF CONTENTS (MATCHES FIGMA) */}
            <aside className="no-print hidden w-56 shrink-0 lg:block">
              <nav className="sticky top-20 space-y-1" aria-label="On this page">
                <div className="type-body mb-2.5 flex items-center gap-2 px-3 font-medium uppercase tracking-wider text-zinc-400">
                  <List className="h-3.5 w-3.5" />
                  <span>On this page</span>
                </div>
                {TOC_ITEMS.map((item) => {
                  const active = activeSection === item.id;
                  return (
                    <a
                      key={item.id}
                      href={`#${item.id}`}
                      onClick={() => setActiveSection(item.id)}
                      className={`type-body block border-l-2 px-3 py-1.5 transition-colors ${
                        active
                          ? "border-[#2563EB] bg-[#EFF6FF]/70 font-medium text-[#2563EB]"
                          : "border-zinc-200 text-zinc-600 hover:border-zinc-400 hover:text-zinc-950"
                      }`}
                    >
                      {item.label}
                    </a>
                  );
                })}
              </nav>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
