"""Clearly separated deterministic mock responses for offline testing without Gemini API calls.

Mock outputs are used ONLY when mock mode is explicitly enabled (`ARCHWISE_MOCK_MODE=true`
or `use_mock=True`) and are explicitly marked as mock-generated so they are never mistaken
for live Gemini responses.
"""

from typing import Optional

from app.schemas.architecture import (
    APIEndpointSpec,
    CommunicationPattern,
    DatabaseInfraDesign,
    DatabaseRecommendation,
    ServiceDefinition,
    SystemArchitecture,
    TableOrCollectionSchema,
)
from app.schemas.requirements import RequirementsSpec
from app.schemas.review import ArchitectureReview, IdentifiedIssue


def mock_requirements_analysis(
    user_input: str,
    project_name_hint: Optional[str] = None,
    expected_scale_hint: Optional[str] = None,
    constraints_hint: Optional[str] = None,
    preferred_tech_hint: Optional[str] = None,
    clarification_answers: Optional[str] = None,
) -> RequirementsSpec:
    """Generate deterministic RequirementsSpec in mock mode."""
    cleaned = user_input.strip()
    is_vague = len(cleaned.split()) < 6 and not clarification_answers

    project_name = project_name_hint or (
        "Mock Architecture Project" if is_vague else cleaned[:48].rstrip(".,")
    )
    scale = expected_scale_hint or (
        "100,000+ registered users, peak 2,500 concurrent requests/sec, sub-200ms P95 API latency"
    )
    constraints = (
        [c.strip() for c in constraints_hint.split(",") if c.strip()]
        if constraints_hint
        else [
            "PCI-DSS compliant payment tokenization (no raw card storage)",
            "High availability (99.95% uptime SLA during peak hours)",
            "Cloud-native deployment with automated CI/CD",
        ]
    )
    if preferred_tech_hint:
        constraints.append(f"Preferred technologies: {preferred_tech_hint}")

    if is_vague:
        return RequirementsSpec(
            project_name=project_name,
            project_description=f"[MOCK MODE] Initial analysis of underspecified input: '{cleaned}'.",
            functional_requirements=[
                "Core user workflow requires domain clarification",
                "User authentication and authorization",
            ],
            non_functional_requirements=[
                "Availability and latency targets pending scale clarification",
            ],
            user_roles=["End User", "Administrator"],
            expected_scale=expected_scale_hint or "Unspecified (clarification required)",
            constraints=constraints,
            assumptions=["[MOCK MODE] Standard web/mobile client access assumed."],
            open_questions=[
                "What are the primary user workflows and domain entities?",
                "What expected concurrent users, peak RPS, and latency SLAs must be supported?",
                "Are there specific compliance, payment, or real-time tracking requirements?",
            ],
            needs_clarification=True,
            clarification_reason=(
                "The project description is too brief to determine core functional boundaries, "
                "data consistency needs, and traffic profile."
            ),
        )

    combined_desc = cleaned
    if clarification_answers:
        combined_desc = f"{cleaned} | Clarifications: {clarification_answers}"

    return RequirementsSpec(
        project_name=project_name,
        project_description=f"[MOCK MODE] Structured requirements derived from: {combined_desc}",
        functional_requirements=[
            "User registration, authentication (JWT/OAuth2), and role-based access control",
            "Catalog / entity management with search and real-time availability updates",
            "Transactional order/workflow processing with state machine transitions",
            "Payment gateway integration with idempotent webhook processing",
            "Real-time status tracking and location/event streaming via WebSockets",
            "Multi-channel asynchronous notifications (push, SMS, email)",
            "Partner/operator management portal and operational analytics",
        ],
        non_functional_requirements=[
            "P95 API latency < 200ms for read paths and < 400ms for transactional writes",
            "99.95% service availability with zero-downtime rolling deployments",
            "Horizontal scalability for bursty peak workloads (3x-5x traffic spikes)",
            "Strong transactional consistency for orders and payments; eventual consistency for analytics",
            "End-to-end TLS 1.3 encryption, rate limiting, and audit logging",
        ],
        user_roles=[
            "End Customer",
            "Merchant / Partner Operator",
            "Fulfillment / Delivery Partner",
            "Platform Administrator",
        ],
        expected_scale=scale,
        constraints=constraints,
        assumptions=[
            "[MOCK MODE] Third-party PSP (Stripe/Razorpay) handles PCI card vaulting.",
            "[MOCK MODE] Real-time updates can tolerate < 2 second propagation delay.",
            "[MOCK MODE] Multi-AZ deployment in a single primary cloud region initially.",
        ],
        open_questions=[
            "Should historical analytics data be retained beyond 24 months in cold storage?",
            "Are multi-currency or multi-region active-active failover requirements planned for Phase 2?",
        ],
        needs_clarification=False,
        clarification_reason=None,
    )


def mock_system_architecture(
    requirements: RequirementsSpec,
    revision_instructions: Optional[str] = None,
) -> SystemArchitecture:
    """Generate deterministic SystemArchitecture in mock mode."""
    revised_note = (
        f" [Revised to address: {revision_instructions[:160]}]" if revision_instructions else ""
    )

    services = [
        ServiceDefinition(
            name="API Gateway & Edge BFF",
            responsibility="TLS termination, JWT validation, rate limiting, request routing, and WebSocket edge.",
            owned_data=["RateLimitBuckets", "EdgeSessionCache"],
            exposed_apis=["HTTPS /api/v1/*", "WSS /ws/tracking"],
            dependencies=["Identity Service", "Order Service", "Catalog Service", "Tracking Service"],
        ),
        ServiceDefinition(
            name="Identity & Access Service",
            responsibility="User authentication, RBAC claims, OAuth2/JWT issuance, and partner onboarding.",
            owned_data=["Users", "Roles", "RefreshTokens"],
            exposed_apis=["POST /auth/login", "POST /auth/refresh", "gRPC AuthService.VerifyToken"],
            dependencies=[],
        ),
        ServiceDefinition(
            name="Catalog & Partner Service",
            responsibility="Partner profiles, menus/inventory, availability status, and geo-filtered discovery.",
            owned_data=["Partners", "CatalogItems", "Availability"],
            exposed_apis=["GET /catalog/search", "PUT /partners/{id}/items"],
            dependencies=["Identity Service"],
        ),
        ServiceDefinition(
            name="Order & Workflow Service",
            responsibility="Cart validation, atomic order creation, state machine orchestration, and saga coordination.",
            owned_data=["Orders", "OrderItems", "OrderEvents"],
            exposed_apis=["POST /orders", "GET /orders/{id}", "PATCH /orders/{id}/status"],
            dependencies=["Catalog & Partner Service", "Payment Service"],
        ),
        ServiceDefinition(
            name="Payment Service",
            responsibility="Idempotent payment intents, PSP webhook verification, refunds, and ledger records.",
            owned_data=["Payments", "LedgerEntries", "IdempotencyKeys"],
            exposed_apis=["POST /payments/intent", "POST /payments/webhooks"],
            dependencies=["Order & Workflow Service"],
        ),
        ServiceDefinition(
            name="Real-Time Tracking & Dispatch Service",
            responsibility="High-frequency partner GPS ingestion, assignment matching, and WebSocket fan-out.",
            owned_data=["PartnerLocations", "DispatchAssignments"],
            exposed_apis=["WSS /ws/tracking/{order_id}", "POST /dispatch/location"],
            dependencies=["Order & Workflow Service"],
        ),
        ServiceDefinition(
            name="Notification Service",
            responsibility="Event-driven delivery of push notifications, SMS, and transactional emails.",
            owned_data=["NotificationTemplates", "DeliveryLogs"],
            exposed_apis=["Async Event Consumer (OrderEvents, DispatchEvents)"],
            dependencies=[],
        ),
    ]

    return SystemArchitecture(
        architecture_style="Domain-Driven Microservices with API Gateway & Event-Driven Core",
        services=services,
        service_responsibilities={s.name: s.responsibility for s in services},
        communication_patterns=[
            CommunicationPattern(
                source="Client Apps (Web/Mobile)",
                target="API Gateway & Edge BFF",
                protocol="HTTPS REST & WebSocket",
                pattern="Synchronous request-response + persistent duplex stream",
                description="External traffic enters through the gateway with JWT auth and rate limiting.",
            ),
            CommunicationPattern(
                source="Order & Workflow Service",
                target="Payment Service",
                protocol="gRPC",
                pattern="Synchronous with idempotency key",
                description="Low-latency internal RPC for payment intent creation and authorization checks.",
            ),
            CommunicationPattern(
                source="Order & Workflow Service",
                target="Notification Service",
                protocol="Kafka / Event Bus",
                pattern="Asynchronous publish-subscribe",
                description="Emits OrderConfirmed, OrderDispatched, and OrderDelivered domain events.",
            ),
            CommunicationPattern(
                source="Real-Time Tracking & Dispatch Service",
                target="Client Apps (Web/Mobile)",
                protocol="WebSocket (via Redis Pub/Sub)",
                pattern="Server-push streaming",
                description="Streams live partner coordinates and ETA updates to subscribed customers.",
            ),
        ],
        api_design=[
            APIEndpointSpec(
                service="Identity & Access Service",
                protocol="REST",
                endpoint_or_topic="POST /api/v1/auth/token",
                purpose="Authenticate users and issue short-lived JWT access + refresh tokens.",
                auth_required=False,
            ),
            APIEndpointSpec(
                service="Catalog & Partner Service",
                protocol="REST",
                endpoint_or_topic="GET /api/v1/catalog/search?lat=&lng=&q=",
                purpose="Geo-aware discovery of active partners and available items.",
                auth_required=False,
            ),
            APIEndpointSpec(
                service="Order & Workflow Service",
                protocol="REST",
                endpoint_or_topic="POST /api/v1/orders",
                purpose="Create order with idempotency-key header and initiate payment workflow.",
                auth_required=True,
            ),
            APIEndpointSpec(
                service="Real-Time Tracking & Dispatch Service",
                protocol="WebSocket",
                endpoint_or_topic="WSS /ws/v1/orders/{order_id}/tracking",
                purpose="Stream real-time delivery status and partner location updates.",
                auth_required=True,
            ),
        ],
        api_gateway_and_auth=(
            "Kong/Envoy API Gateway handles TLS 1.3 termination, token bucket rate limiting, "
            "circuit breaking, and JWT signature validation. Short-lived RS256 JWTs (15 min) "
            "carry RBAC roles; internal service-to-service traffic uses mTLS."
            f"{revised_note}"
        ),
        technology_recommendations={
            "API Gateway": "Envoy / Kong Gateway with Redis rate limiting",
            "Core Services": "Python (FastAPI) or Go for high-concurrency tracking & order paths",
            "Internal RPC": "gRPC with Protobuf contracts and deadline propagation",
            "Real-Time Streaming": "WebSockets backed by Redis Pub/Sub",
            "Event Backbone": "Apache Kafka (or Amazon MSK) with Outbox pattern",
            "Auth & Security": "OAuth2 / OIDC + RS256 JWT + mTLS service mesh",
        },
        architecture_diagram="""flowchart TD
    Client["Web & Mobile Clients"] -->|HTTPS / WSS| GW["API Gateway & Rate Limiter"]
    GW -->|REST| Auth["Identity Service"]
    GW -->|REST| Catalog["Catalog & Partner Service"]
    GW -->|REST| Order["Order & Workflow Service"]
    GW -->|WSS| Tracking["Tracking & Dispatch Service"]
    Order -->|gRPC| Payment["Payment Service"]
    Order -->|Outbox Events| Kafka["Event Bus / Kafka"]
    Tracking -->|Location Events| Kafka
    Kafka --> Notify["Notification Service"]
    Kafka --> Tracking""",
        design_rationale=(
            f"[MOCK MODE] Selected a domain-oriented microservices architecture for '{requirements.project_name}' "
            f"to isolate high-throughput real-time tracking writes from transactional order/payment flows "
            f"while keeping independent scaling boundaries.{revised_note}"
        ),
        trade_offs=[
            "Microservices increase operational and distributed tracing overhead compared to a modular monolith.",
            "Saga + Outbox pattern adds eventual consistency complexity between orders and notifications.",
            "gRPC requires schema governance but reduces internal serialization latency under peak load.",
        ],
    )


def mock_database_infra_design(
    requirements: RequirementsSpec,
    revision_instructions: Optional[str] = None,
) -> DatabaseInfraDesign:
    """Generate deterministic DatabaseInfraDesign in mock mode."""
    revised_note = (
        f" [Revised to address: {revision_instructions[:160]}]" if revision_instructions else ""
    )

    return DatabaseInfraDesign(
        database_choices=[
            DatabaseRecommendation(
                name="Core Transactional DB",
                database_type="Relational",
                technology="PostgreSQL 16 (Primary + Read Replicas)",
                purpose="Users, orders, order line items, payment ledger, and transactional outbox.",
                justification="ACID transactions, foreign-key integrity, and row-level locking prevent double-charges and inconsistent order state.",
            ),
            DatabaseRecommendation(
                name="Catalog & Preferences Store",
                database_type="Document",
                technology="MongoDB (or PostgreSQL JSONB)",
                purpose="Flexible partner menus, nested modifiers, operating hours, and metadata.",
                justification="Schema flexibility supports heterogeneous catalogs with fast single-document reads.",
            ),
            DatabaseRecommendation(
                name="Hot Cache & Geo Index",
                database_type="Key-Value / In-Memory",
                technology="Redis Cluster (with GeoHash & Pub/Sub)",
                purpose="Live partner coordinates (GEOADD), session/rate-limit counters, hot catalog cache, and WebSocket fan-out.",
                justification="Sub-millisecond reads/writes handle high-frequency GPS pings without overloading PostgreSQL.",
            ),
        ],
        schema_design=[
            TableOrCollectionSchema(
                name="users",
                database="Core Transactional DB (PostgreSQL)",
                columns_or_fields=[
                    "id UUID",
                    "email VARCHAR(255) UNIQUE",
                    "password_hash TEXT",
                    "role VARCHAR(32)",
                    "created_at TIMESTAMPTZ",
                ],
                primary_key="id",
                relationships=["1:N with orders"],
                indexes=["idx_users_email (UNIQUE)", "idx_users_role"],
            ),
            TableOrCollectionSchema(
                name="orders",
                database="Core Transactional DB (PostgreSQL)",
                columns_or_fields=[
                    "id UUID",
                    "customer_id UUID",
                    "partner_id UUID",
                    "delivery_partner_id UUID",
                    "status VARCHAR(32)",
                    "total_cents BIGINT",
                    "idempotency_key VARCHAR(128) UNIQUE",
                    "created_at TIMESTAMPTZ",
                ],
                primary_key="id",
                relationships=["N:1 -> users.id", "1:1 -> payments.order_id"],
                indexes=[
                    "idx_orders_customer_created (customer_id, created_at DESC)",
                    "idx_orders_status_created (status, created_at)",
                    "idx_orders_idempotency (UNIQUE)",
                ],
            ),
            TableOrCollectionSchema(
                name="payments",
                database="Core Transactional DB (PostgreSQL)",
                columns_or_fields=[
                    "id UUID",
                    "order_id UUID",
                    "psp_reference VARCHAR(128)",
                    "amount_cents BIGINT",
                    "status VARCHAR(32)",
                    "created_at TIMESTAMPTZ",
                ],
                primary_key="id",
                relationships=["1:1 -> orders.id"],
                indexes=["idx_payments_order_id", "idx_payments_psp_ref (UNIQUE)"],
            ),
        ],
        entity_relationship_diagram="""erDiagram
    USERS ||--o{ ORDERS : places
    ORDERS ||--|| PAYMENTS : settles
    ORDERS ||--o{ ORDER_ITEMS : contains
    PARTNERS ||--o{ ORDERS : fulfills""",
        caching_strategy=(
            "Cache-aside pattern in Redis Cluster for partner profiles and hot menus (TTL 5-15 min) "
            "with event-driven cache invalidation on catalog updates. Write-through / ephemeral TTL "
            "entries for live partner GPS coordinates (30s TTL). Randomized jitter on TTLs prevents cache stampedes."
            f"{revised_note}"
        ),
        messaging_strategy=(
            "Apache Kafka with partitioned topics (orders.events, dispatch.locations, notifications.send) "
            "keyed by order_id to preserve per-order ordering. Transactional Outbox table in PostgreSQL "
            "guarantees at-least-once event publishing; idempotent consumers and Dead Letter Queues (DLQ) "
            "handle transient downstream failures."
        ),
        infrastructure_components=[
            "Managed Kubernetes (EKS/GKE) with Horizontal Pod Autoscaler",
            "Multi-AZ PostgreSQL Managed Service with Read Replicas",
            "Redis Cluster across 3 Availability Zones",
            "Managed Kafka (MSK/Confluent) with 3x replication factor",
            "Application Load Balancer + Cloud CDN + WAF",
            "Prometheus, Grafana, OpenTelemetry, and centralized structured logging",
        ],
        deployment_architecture=(
            f"[MOCK MODE] Containerized microservices deployed on Kubernetes across 3 Availability Zones "
            f"for '{requirements.project_name}', fronted by WAF + ALB, with GitOps CI/CD (blue/green or canary rollouts)."
        ),
        scaling_strategy=(
            "Horizontal pod autoscaling on CPU/RPS and Kafka consumer lag; read-heavy catalog queries "
            "offloaded to Redis and PostgreSQL read replicas; partition Kafka topics and shard Redis by geo-region "
            "as concurrent tracking load grows. Vertical scaling reserved for primary PostgreSQL write node before sharding."
        ),
        reliability_considerations=(
            "Automated daily PostgreSQL snapshots plus continuous WAL archiving for Point-In-Time Recovery (RPO < 5 min), "
            "Multi-AZ automatic failover (RTO < 60s), circuit breakers and exponential backoff on PSP calls, "
            "and DLQ replay tooling for failed notifications."
        ),
    )


def mock_architecture_review(
    requirements: RequirementsSpec,
    system_arch: SystemArchitecture,
    db_design: DatabaseInfraDesign,
    revision_count: int = 0,
) -> ArchitectureReview:
    """Generate deterministic ArchitectureReview in mock mode.

    On revision_count == 0, if the user input explicitly mentions 'strict review' or
    if testing rejection, or normally approves cleanly; let's inspect the artifacts so
    the mock reviewer genuinely checks consistency.
    """
    issues: list[IdentifiedIssue] = []

    if not system_arch.api_gateway_and_auth:
        issues.append(
            IdentifiedIssue(
                title="Missing Edge Rate Limiting & Auth Detail",
                description="API Gateway authentication and rate limiting strategy is underspecified.",
                category="Security",
                severity="high",
                target_agent="system_architect",
                recommendation="Specify JWT validation, RBAC enforcement, and per-client rate limiting at the gateway.",
            )
        )

    if not db_design.reliability_considerations:
        issues.append(
            IdentifiedIssue(
                title="Missing Backup & Failover Plan",
                description="Reliability and disaster recovery strategy is missing.",
                category="Reliability",
                severity="high",
                target_agent="database_architect",
                recommendation="Add RPO/RTO targets, automated backups, and multi-AZ failover.",
            )
        )

    if issues:
        return ArchitectureReview(
            approval_status="rejected",
            overall_score=68,
            identified_issues=issues,
            severity="high",
            recommendations=[i.recommendation for i in issues],
            revision_instructions={
                i.target_agent: i.recommendation for i in issues if i.target_agent != "both"
            },
            review_summary="[MOCK MODE] Architecture rejected due to high-severity gaps requiring revision.",
        )

    return ArchitectureReview(
        approval_status="approved",
        overall_score=91 if revision_count == 0 else 94,
        identified_issues=[
            IdentifiedIssue(
                title="Cross-Region Disaster Recovery Deferral",
                description="Current deployment targets Multi-AZ in one region; multi-region DR is not yet active-active.",
                category="Reliability",
                severity="low",
                target_agent="database_architect",
                recommendation="Document Phase 2 cross-region backup replication and failover runbooks.",
            )
        ],
        severity="low",
        recommendations=[
            "Enforce contract tests for gRPC and Kafka event schemas in CI.",
            "Run periodic chaos/failover drills on Redis and PostgreSQL replicas.",
            "Monitor P99 WebSocket broadcast latency under simulated 3x peak load.",
        ],
        revision_instructions={},
        review_summary=(
            f"[MOCK MODE] Architecture approved for '{requirements.project_name}'. "
            f"Service boundaries, API design, polyglot persistence, caching, messaging, and scaling "
            f"controls align well with the stated scale ({requirements.expected_scale})."
        ),
    )
