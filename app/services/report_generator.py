"""Deterministic Markdown technical architecture report generator (non-LLM workflow service)."""

from datetime import datetime, timezone
from typing import Optional

from app.schemas.architecture import DatabaseInfraDesign, SystemArchitecture
from app.schemas.requirements import RequirementsSpec
from app.schemas.review import ArchitectureReview


def generate_architecture_report(
    *,
    requirements: RequirementsSpec,
    system_architecture: SystemArchitecture,
    database_infra_design: DatabaseInfraDesign,
    reviewer_feedback: Optional[ArchitectureReview] = None,
    revision_count: int = 0,
    is_mock: bool = False,
) -> str:
    """Compile the final structured Markdown technical architecture report.

    This is an ordinary deterministic formatting function (not an LLM agent).
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mock_banner = (
        "\n> **[MOCK MODE NOTICE]**: Generated in offline mock mode for testing; "
        "not produced by live Google Gemini API calls.\n"
        if is_mock
        else ""
    )

    review_status = reviewer_feedback.approval_status.upper() if reviewer_feedback else "PENDING"
    review_score = f"{reviewer_feedback.overall_score}/100" if reviewer_feedback else "N/A"

    lines: list[str] = [
        f"# Technical Architecture Report — {requirements.project_name}",
        "",
        f"**Generated:** {timestamp} | **Review Status:** {review_status} ({review_score}) | **Revisions:** {revision_count}",
        mock_banner,
        "---",
        "",
        "## 1. Executive Summary",
        "",
        requirements.project_description,
        "",
        f"- **Selected Architecture Style:** {system_architecture.architecture_style}",
        f"- **Expected Scale:** {requirements.expected_scale}",
        f"- **Core Services / Modules:** {len(system_architecture.services)}",
        f"- **Datastores Selected:** {', '.join(db.technology for db in database_infra_design.database_choices) or 'N/A'}",
        "",
        "## 2. Requirements Analysis",
        "",
        "### Functional Requirements",
        *[f"- {req}" for req in requirements.functional_requirements],
        "",
        "### Non-Functional Requirements",
        *[f"- {nfr}" for nfr in requirements.non_functional_requirements],
        "",
        "### User Roles",
        *[f"- {role}" for role in requirements.user_roles],
        "",
        "### Constraints & Assumptions",
        "**Constraints:**",
        *([f"- {c}" for c in requirements.constraints] or ["- None specified"]),
        "",
        "**Assumptions:**",
        *([f"- {a}" for a in requirements.assumptions] or ["- None specified"]),
        "",
    ]

    if requirements.open_questions:
        lines.extend(
            [
                "**Open Questions:**",
                *[f"- {q}" for q in requirements.open_questions],
                "",
            ]
        )

    lines.extend(
        [
            "## 3. Architecture Style",
            "",
            f"**Style:** {system_architecture.architecture_style}",
            "",
            system_architecture.design_rationale,
            "",
            "## 4. System Architecture Diagram",
            "",
            "```mermaid",
            system_architecture.architecture_diagram,
            "```",
            "",
            "## 5. Microservices / Modules",
            "",
        ]
    )

    for svc in system_architecture.services:
        lines.extend(
            [
                f"### {svc.name}",
                f"- **Responsibility:** {svc.responsibility}",
                f"- **Owned Data:** {', '.join(svc.owned_data) or 'N/A'}",
                f"- **Exposed APIs:** {', '.join(svc.exposed_apis) or 'N/A'}",
                f"- **Dependencies:** {', '.join(svc.dependencies) or 'None'}",
                "",
            ]
        )

    lines.extend(
        [
            "### Communication Patterns",
            "",
            "| Source | Target | Protocol | Pattern | Description |",
            "|---|---|---|---|---|",
        ]
    )
    for cp in system_architecture.communication_patterns:
        lines.append(
            f"| {cp.source} | {cp.target} | {cp.protocol} | {cp.pattern} | {cp.description} |"
        )

    lines.extend(
        [
            "",
            "## 6. API Design",
            "",
            system_architecture.api_gateway_and_auth or "Standard API gateway and token-based authentication.",
            "",
            "| Service | Protocol | Endpoint / Topic | Purpose | Auth Required |",
            "|---|---|---|---|---|",
        ]
    )
    for ep in system_architecture.api_design:
        auth_flag = "Yes" if ep.auth_required else "No"
        lines.append(
            f"| {ep.service} | {ep.protocol} | `{ep.endpoint_or_topic}` | {ep.purpose} | {auth_flag} |"
        )

    lines.extend(
        [
            "",
            "## 7. Database Recommendations",
            "",
        ]
    )
    for db in database_infra_design.database_choices:
        lines.extend(
            [
                f"### {db.name} ({db.technology} — {db.database_type})",
                f"- **Purpose:** {db.purpose}",
                f"- **Justification:** {db.justification}",
                "",
            ]
        )

    lines.extend(
        [
            "## 8. Database Schema",
            "",
            "```mermaid",
            database_infra_design.entity_relationship_diagram,
            "```",
            "",
        ]
    )
    for tbl in database_infra_design.schema_design:
        lines.extend(
            [
                f"### `{tbl.name}` ({tbl.database})",
                f"- **Primary Key:** `{tbl.primary_key}`",
                f"- **Columns / Fields:** {', '.join(f'`{c}`' for c in tbl.columns_or_fields)}",
                f"- **Relationships:** {', '.join(tbl.relationships) or 'None'}",
                f"- **Indexes:** {', '.join(f'`{idx}`' for idx in tbl.indexes) or 'Primary key only'}",
                "",
            ]
        )

    lines.extend(
        [
            "## 9. Infrastructure Architecture",
            "",
            database_infra_design.deployment_architecture,
            "",
            "**Infrastructure Components:**",
            *[f"- {comp}" for comp in database_infra_design.infrastructure_components],
            "",
            "**Caching Strategy:**",
            database_infra_design.caching_strategy,
            "",
            "**Messaging & Event Strategy:**",
            database_infra_design.messaging_strategy,
            "",
            "## 10. Scalability Strategy",
            "",
            database_infra_design.scaling_strategy,
            "",
            "## 11. Security Considerations",
            "",
            system_architecture.api_gateway_and_auth or "TLS in transit, encryption at rest, and RBAC.",
            "",
            "**Reliability & Fault Tolerance:**",
            database_infra_design.reliability_considerations,
            "",
            "## 12. Architecture Review",
            "",
        ]
    )

    if reviewer_feedback:
        lines.extend(
            [
                f"- **Decision:** {reviewer_feedback.approval_status.upper()}",
                f"- **Overall Score:** {reviewer_feedback.overall_score}/100",
                f"- **Highest Severity:** {reviewer_feedback.severity.upper()}",
                "",
                reviewer_feedback.review_summary,
                "",
            ]
        )
        if reviewer_feedback.identified_issues:
            lines.append("### Identified Issues")
            for issue in reviewer_feedback.identified_issues:
                lines.append(
                    f"- **[{issue.severity.upper()}] {issue.title}** ({issue.category} / {issue.target_agent}): "
                    f"{issue.description} *Recommendation:* {issue.recommendation}"
                )
            lines.append("")
    else:
        lines.append("Review not yet completed.")
        lines.append("")

    lines.extend(
        [
            "## 13. Technology Stack",
            "",
            "| Layer / Concern | Recommendation |",
            "|---|---|",
            *[
                f"| {layer} | {tech} |"
                for layer, tech in system_architecture.technology_recommendations.items()
            ],
            "",
            "## 14. Trade-offs and Recommendations",
            "",
            "**Architectural Trade-offs:**",
            *([f"- {t}" for t in system_architecture.trade_offs] or ["- None documented"]),
            "",
            "**Reviewer Recommendations:**",
            *(
                [f"- {r}" for r in reviewer_feedback.recommendations]
                if reviewer_feedback and reviewer_feedback.recommendations
                else ["- None additional"]
            ),
            "",
        ]
    )

    return "\n".join(lines)
