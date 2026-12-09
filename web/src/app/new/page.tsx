"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Check, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { archwiseApi } from "@/lib/api";

interface ExamplePrompt {
  id: string;
  title: string;
  domain: string;
  project_name: string;
  description: string;
  expected_scale: string;
  constraints: string;
  preferred_technologies: string;
}

const EXAMPLE_PROMPTS: ExamplePrompt[] = [
  {
    id: "swiggy",
    title: "Food Delivery Platform",
    domain: "Marketplace and real-time geo tracking",
    project_name: "QuickBite Delivery Platform",
    description:
      "Build a food delivery platform similar to Swiggy supporting 100,000 users, real-time order tracking, restaurant management, payments, delivery partner management, and notifications.",
    expected_scale: "100,000+ active users, 2,500 peak RPS",
    constraints: "PCI-DSS compliant payment tokenization, 99.95% uptime SLA, Multi-AZ deployment",
    preferred_technologies: "Python (FastAPI), PostgreSQL, Redis, Kafka",
  },
  {
    id: "b2b-saas",
    title: "B2B Product Analytics",
    domain: "Multi-tenant ingestion and analytics",
    project_name: "PulseMetrics Telemetry Cloud",
    description:
      "Build a multi-tenant B2B product analytics platform ingesting high-volume clickstream events, supporting custom funnel queries, role-based team workspaces, alerting webhooks, and usage-based billing.",
    expected_scale: "5,000 enterprise orgs, 50,000 events/sec",
    constraints: "Strict tenant data isolation, SOC 2 audit logs, 13-month hot retention",
    preferred_technologies: "TypeScript/Go, PostgreSQL, ClickHouse, Kafka",
  },
  {
    id: "telehealth",
    title: "Telehealth & Video Consults",
    domain: "Healthcare scheduling and HIPAA compliance",
    project_name: "CareBridge Telehealth",
    description:
      "Design a telemedicine platform enabling patient scheduling, encrypted HD video consultations, electronic prescriptions, clinical notes, lab integrations, and insurance claims processing.",
    expected_scale: "250,000 patients, 5,000 concurrent consults",
    constraints: "HIPAA & HITECH compliance, end-to-end encryption, immutable clinical audit trail",
    preferred_technologies: "Python, PostgreSQL, WebRTC, Kubernetes",
  },
];

export default function NewProjectPage() {
  const router = useRouter();
  const [selectedTemplate, setSelectedTemplate] = useState<string | null>(null);

  const [projectName, setProjectName] = useState("");
  const [description, setDescription] = useState("");
  const [expectedScale, setExpectedScale] = useState("");
  const [constraints, setConstraints] = useState("");
  const [preferredTech, setPreferredTech] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const applyPreset = (preset: ExamplePrompt) => {
    setSelectedTemplate(preset.id);
    setProjectName(preset.project_name);
    setDescription(preset.description);
    setExpectedScale(preset.expected_scale);
    setConstraints(preset.constraints);
    setPreferredTech(preset.preferred_technologies);
    setError(null);
  };

  const resetForm = () => {
    setSelectedTemplate(null);
    setProjectName("");
    setDescription("");
    setExpectedScale("");
    setConstraints("");
    setPreferredTech("");
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (projectName.trim().length < 2) {
      setError("Enter a project name (at least 2 characters).");
      return;
    }
    if (description.trim().length < 10) {
      setError("Enter an application description (at least 10 characters).");
      return;
    }

    setSubmitting(true);
    try {
      const project = await archwiseApi.createProject({
        project_name: projectName.trim(),
        description: description.trim(),
        expected_scale: expectedScale.trim() || null,
        constraints: constraints.trim() || null,
        preferred_technologies: preferredTech.trim() || null,
      });

      const run = await archwiseApi.generateArchitecture({
        project_id: project.project_id,
        project_name: project.project_name,
        requirements: description.trim(),
        expected_scale: expectedScale.trim() || null,
        constraints: constraints.trim() || null,
        preferred_technologies: preferredTech.trim() || null,
      });

      router.push(`/executions/${run.thread_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start architecture generation.");
      setSubmitting(false);
    }
  };

  const constraintList = constraints
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  const techList = preferredTech
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

  return (
    <div className="space-y-7">
      <div className="flex flex-col justify-between gap-3 border-b border-zinc-200 pb-5 sm:flex-row sm:items-end">
        <div>
          <h1 className="type-title">New Specification</h1>
          <p className="type-body mt-1 text-zinc-500">
            Define functional scope, expected scale, and technical constraints.
          </p>
        </div>

        {(projectName || description || expectedScale || constraints || preferredTech) && (
          <Button type="button" variant="ghost" onClick={resetForm}>
            <RotateCcw className="h-4 w-4" /> Reset fields
          </Button>
        )}
      </div>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        {/* Left: Specification Form */}
        <div className="space-y-8 lg:col-span-8">
          {error && <ErrorAlert error={error} title="Could not start architecture run" />}

          {/* Section 1 */}
          <section className="space-y-4">
            <h2 className="type-heading border-b border-zinc-200 pb-2">
              System identity &amp; scope
            </h2>

            <div>
              <label
                htmlFor="projectName"
                className="type-body mb-1.5 block font-medium text-zinc-800"
              >
                Project name
              </label>
              <input
                id="projectName"
                type="text"
                value={projectName}
                onChange={(e) => setProjectName(e.target.value)}
                placeholder="e.g., QuickBite Food Delivery Platform"
                className="type-body w-full rounded-md border border-zinc-200 bg-white px-3.5 py-2 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15"
              />
            </div>

            <div>
              <label
                htmlFor="description"
                className="type-body mb-1.5 block font-medium text-zinc-800"
              >
                Requirements &amp; domain description
              </label>
              <textarea
                id="description"
                rows={7}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe core user journeys, real-time workflows, payment or third-party integrations, and reliability goals..."
                className="type-body w-full rounded-md border border-zinc-200 bg-white px-3.5 py-2.5 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15"
              />
            </div>
          </section>

          {/* Section 2 */}
          <section className="space-y-4">
            <h2 className="type-heading border-b border-zinc-200 pb-2">
              Scale, constraints &amp; stack
            </h2>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="expectedScale"
                  className="type-body mb-1.5 block font-medium text-zinc-800"
                >
                  Expected users &amp; throughput
                </label>
                <input
                  id="expectedScale"
                  type="text"
                  value={expectedScale}
                  onChange={(e) => setExpectedScale(e.target.value)}
                  placeholder="e.g., 100,000 users, 2,500 peak RPS"
                  className="type-body w-full rounded-md border border-zinc-200 bg-white px-3.5 py-2 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15"
                />
              </div>

              <div>
                <label
                  htmlFor="preferredTech"
                  className="type-body mb-1.5 block font-medium text-zinc-800"
                >
                  Preferred technologies
                </label>
                <input
                  id="preferredTech"
                  type="text"
                  value={preferredTech}
                  onChange={(e) => setPreferredTech(e.target.value)}
                  placeholder="e.g., Python, FastAPI, PostgreSQL"
                  className="type-body w-full rounded-md border border-zinc-200 bg-white px-3.5 py-2 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="constraints"
                className="type-body mb-1.5 block font-medium text-zinc-800"
              >
                Technical &amp; compliance constraints
              </label>
              <textarea
                id="constraints"
                rows={3}
                value={constraints}
                onChange={(e) => setConstraints(e.target.value)}
                placeholder="Comma-separated constraints, e.g., PCI-DSS compliance, 99.95% uptime SLA, Multi-AZ deployment"
                className="type-body w-full rounded-md border border-zinc-200 bg-white px-3.5 py-2 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15"
              />
            </div>
          </section>

          <div className="lg:hidden">
            <Button
              type="submit"
              variant="primary"
              size="md"
              disabled={submitting}
              className="w-full"
            >
              {submitting ? "Launching workflow..." : "Generate architecture"}
              <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {/* Right: Sticky Templates & Live Summary */}
        <aside className="lg:col-span-4">
          <div className="sticky top-20 space-y-5">
            <div className="rounded-lg border border-zinc-200 bg-white p-4">
              <h2 className="type-heading">Templates</h2>
              <div className="mt-3 divide-y divide-zinc-100">
                {EXAMPLE_PROMPTS.map((preset) => {
                  const active = selectedTemplate === preset.id;
                  return (
                    <button
                      key={preset.id}
                      type="button"
                      onClick={() => applyPreset(preset)}
                      className={`type-body flex w-full items-start justify-between gap-2 py-2.5 text-left transition-colors ${active ? "text-[#2563EB]" : "text-zinc-800 hover:text-zinc-950"
                        }`}
                    >
                      <div>
                        <div className="font-medium">{preset.title}</div>
                        <div className="text-zinc-500">{preset.domain}</div>
                      </div>
                      {active && <Check className="mt-1 h-4 w-4 shrink-0 text-[#2563EB]" />}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="rounded-lg border border-zinc-200 bg-[#FAFAFA] p-4">
              <h2 className="type-heading">Specification summary</h2>

              <dl className="type-body mt-3 space-y-2.5">
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-zinc-500">Project</dt>
                  <dd className="max-w-[180px] truncate text-right font-medium text-zinc-950">
                    {projectName.trim() || "Untitled"}
                  </dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-zinc-500">Scale</dt>
                  <dd className="max-w-[180px] truncate text-right text-zinc-900">
                    {expectedScale.trim() || "Unset"}
                  </dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-zinc-500">Constraints</dt>
                  <dd className="text-zinc-900">
                    {constraintList.length > 0 ? `${constraintList.length} defined` : "None"}
                  </dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-zinc-500">Stack</dt>
                  <dd className="max-w-[180px] truncate text-right text-zinc-900">
                    {techList.length > 0 ? techList.join(", ") : "Open"}
                  </dd>
                </div>
              </dl>

              <Button
                type="submit"
                variant="primary"
                size="md"
                disabled={submitting}
                className="mt-5 hidden w-full lg:inline-flex"
              >
                {submitting ? "Launching workflow..." : "Generate architecture"}
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </aside>
      </form>
    </div>
  );
}
