"""Pydantic schemas for System Architect and Database & Infrastructure Architect outputs."""

from pydantic import BaseModel, Field


class ServiceDefinition(BaseModel):
    """Logical service or module boundary in the system architecture."""

    name: str = Field(..., description="Service or module name.")
    responsibility: str = Field(..., description="Core business capability owned by this component.")
    owned_data: list[str] = Field(
        default_factory=list,
        description="Domain entities or data aggregates owned by this service.",
    )
    exposed_apis: list[str] = Field(
        default_factory=list,
        description="Primary endpoints, RPC methods, or event interfaces exposed.",
    )
    dependencies: list[str] = Field(
        default_factory=list,
        description="Other internal services or external systems this component depends on.",
    )


class CommunicationPattern(BaseModel):
    """Interaction pattern between two components or layers."""

    source: str = Field(..., description="Originating service or client.")
    target: str = Field(..., description="Receiving service, gateway, or broker.")
    protocol: str = Field(..., description="Protocol used (e.g., REST, gRPC, WebSocket, Kafka/Event).")
    pattern: str = Field(..., description="Synchronous request-response, streaming, or async event-driven.")
    description: str = Field(..., description="Purpose and payload characteristics of the communication.")


class APIEndpointSpec(BaseModel):
    """High-level API contract entry."""

    service: str = Field(..., description="Owning service or API gateway route group.")
    protocol: str = Field(..., description="REST, GraphQL, gRPC, or WebSocket.")
    endpoint_or_topic: str = Field(..., description="Route path, RPC method, or WebSocket channel.")
    purpose: str = Field(..., description="What operation this interface provides.")
    auth_required: bool = Field(default=True, description="Whether authentication is required.")


class SystemArchitecture(BaseModel):
    """Structured output produced by Agent 2: System Architect."""

    architecture_style: str = Field(
        ...,
        description="Chosen style (Monolith, Modular Monolith, Microservices, or Hybrid) with brief label.",
    )
    services: list[ServiceDefinition] = Field(
        default_factory=list,
        description="List of bounded services or modules in the system.",
    )
    service_responsibilities: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of service/module name to concise responsibility description.",
    )
    communication_patterns: list[CommunicationPattern] = Field(
        default_factory=list,
        description="Defined inter-service and client-server communication flows.",
    )
    api_design: list[APIEndpointSpec] = Field(
        default_factory=list,
        description="Representative API contracts across REST, GraphQL, gRPC, or WebSockets.",
    )
    api_gateway_and_auth: str = Field(
        default="",
        description="API gateway, edge routing, rate limiting, and authentication/authorization design.",
    )
    technology_recommendations: dict[str, str] = Field(
        default_factory=dict,
        description="Recommended technologies keyed by architectural layer or concern.",
    )
    architecture_diagram: str = Field(
        ...,
        description="Valid Mermaid.js system architecture diagram (e.g., flowchart TD).",
    )
    design_rationale: str = Field(
        ...,
        description="Explanation of why the chosen architecture style and patterns fit the requirements.",
    )
    trade_offs: list[str] = Field(
        default_factory=list,
        description="Key architectural trade-offs and mitigation notes.",
    )


class DatabaseRecommendation(BaseModel):
    """Database engine selection for a specific workload."""

    name: str = Field(..., description="Logical datastore name (e.g., Core Transactional DB).")
    database_type: str = Field(
        ...,
        description="Category: Relational, Document, Key-Value, Graph, Time-Series, or Search.",
    )
    technology: str = Field(..., description="Recommended engine (e.g., PostgreSQL, Redis, MongoDB).")
    purpose: str = Field(..., description="Workloads and data domains stored in this datastore.")
    justification: str = Field(..., description="Why this database model fits access patterns and scale.")


class TableOrCollectionSchema(BaseModel):
    """Schema specification for a core table or collection."""

    name: str = Field(..., description="Table or collection name.")
    database: str = Field(..., description="Logical datastore where this entity lives.")
    columns_or_fields: list[str] = Field(
        default_factory=list,
        description="Key fields with types/constraints (e.g., 'id UUID PK', 'status VARCHAR').",
    )
    primary_key: str = Field(..., description="Primary key or partition key definition.")
    relationships: list[str] = Field(
        default_factory=list,
        description="Foreign keys or logical references to other entities.",
    )
    indexes: list[str] = Field(
        default_factory=list,
        description="Important secondary, composite, geospatial, or TTL indexes.",
    )


class DatabaseInfraDesign(BaseModel):
    """Structured output produced by Agent 3: Database & Infrastructure Architect."""

    database_choices: list[DatabaseRecommendation] = Field(
        default_factory=list,
        description="Selected databases across relational, document, key-value, or graph paradigms.",
    )
    schema_design: list[TableOrCollectionSchema] = Field(
        default_factory=list,
        description="Core data models, relationships, and indexes.",
    )
    entity_relationship_diagram: str = Field(
        ...,
        description="Valid Mermaid.js entity relationship diagram (erDiagram).",
    )
    caching_strategy: str = Field(
        ...,
        description="Caching layers, eviction policies, invalidation strategy, and hot-key handling.",
    )
    messaging_strategy: str = Field(
        ...,
        description="Message queues, event streaming topics, delivery guarantees, and DLQ handling.",
    )
    infrastructure_components: list[str] = Field(
        default_factory=list,
        description="Compute, networking, load balancing, storage, and observability components.",
    )
    deployment_architecture: str = Field(
        ...,
        description="Container/orchestration topology, environments, CI/CD, and multi-AZ/region layout.",
    )
    scaling_strategy: str = Field(
        ...,
        description="Horizontal and vertical scaling mechanisms for compute, databases, and queues.",
    )
    reliability_considerations: str = Field(
        ...,
        description="Backups, point-in-time recovery, failover, circuit breakers, and fault tolerance.",
    )
