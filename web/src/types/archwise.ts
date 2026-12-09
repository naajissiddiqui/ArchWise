/** TypeScript types mirroring ArchWise FastAPI Pydantic schemas. */

export interface HealthResponse {
  status: "ok" | "degraded";
  app_name: string;
  gemini_model: string;
  has_api_key: boolean;
  database_configured: boolean;
  database_connected: boolean;
  mock_mode_default: boolean;
}

export interface UserResponse {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
  updated_at: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  full_name: string;
  password: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserResponse;
}

export interface ProjectCreateRequest {
  project_name: string;
  description: string;
  user_id?: string | null;
  expected_scale?: string | null;
  constraints?: string | null;
  preferred_technologies?: string | null;
}

export interface ProjectResponse {
  project_id: string;
  user_id?: string | null;
  project_name: string;
  description: string;
  expected_scale?: string | null;
  constraints?: string | null;
  preferred_technologies?: string | null;
  latest_thread_id?: string | null;
  latest_status?: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkflowRunItem {
  thread_id: string;
  project_id?: string | null;
  user_id?: string | null;
  user_input: string;
  is_mock: boolean;
  status: string;
  revision_count: number;
  created_at: string;
  updated_at: string;
  project_name?: string | null;
}

export interface RequirementsSpec {
  project_name: string;
  project_description: string;
  functional_requirements: string[];
  non_functional_requirements: string[];
  user_roles: string[];
  expected_scale: string;
  constraints: string[];
  assumptions: string[];
  open_questions: string[];
  needs_clarification: boolean;
  clarification_reason?: string | null;
}

export interface ServiceDefinition {
  name: string;
  responsibility: string;
  owned_data: string[];
  exposed_apis: string[];
  dependencies: string[];
}

export interface CommunicationPattern {
  source: string;
  target: string;
  protocol: string;
  pattern: string;
  description: string;
}

export interface APIEndpointSpec {
  service: string;
  protocol: string;
  endpoint_or_topic: string;
  purpose: string;
  auth_required: boolean;
}

export interface SystemArchitecture {
  architecture_style: string;
  services: ServiceDefinition[];
  service_responsibilities: Record<string, string>;
  communication_patterns: CommunicationPattern[];
  api_design: APIEndpointSpec[];
  api_gateway_and_auth: string;
  technology_recommendations: Record<string, string>;
  architecture_diagram: string;
  design_rationale: string;
  trade_offs: string[];
}

export interface DatabaseRecommendation {
  name: string;
  database_type: string;
  technology: string;
  purpose: string;
  justification: string;
}

export interface TableOrCollectionSchema {
  name: string;
  database: string;
  columns_or_fields: string[];
  primary_key: string;
  relationships: string[];
  indexes: string[];
}

export interface DatabaseInfraDesign {
  database_choices: DatabaseRecommendation[];
  schema_design: TableOrCollectionSchema[];
  entity_relationship_diagram: string;
  caching_strategy: string;
  messaging_strategy: string;
  infrastructure_components: string[];
  deployment_architecture: string;
  scaling_strategy: string;
  reliability_considerations: string;
}

export interface IdentifiedIssue {
  title: string;
  description: string;
  category: string;
  severity: "low" | "medium" | "high" | "critical";
  target_agent: "system_architect" | "database_architect" | "both";
  recommendation: string;
}

export interface ArchitectureReview {
  approval_status: "approved" | "rejected";
  overall_score: number;
  identified_issues: IdentifiedIssue[];
  severity: "none" | "low" | "medium" | "high" | "critical";
  recommendations: string[];
  revision_instructions: Record<string, string>;
  review_summary: string;
}

export interface GenerateArchitectureRequest {
  project_id?: string | null;
  user_id?: string | null;
  project_name?: string | null;
  requirements: string;
  expected_scale?: string | null;
  constraints?: string | null;
  preferred_technologies?: string | null;
  use_mock?: boolean | null;
}

export interface ResumeWorkflowRequest {
  clarification_answers?: string | null;
  approved?: boolean | null;
  additional_notes?: string | null;
}

export interface WorkflowStatusResponse {
  thread_id: string;
  project_id?: string | null;
  user_id?: string | null;
  execution_status: string;
  is_mock: boolean;
  revision_count: number;
  max_revisions: number;
  agent_statuses: Record<string, string>;
  execution_log: string[];
  needs_clarification: boolean;
  open_questions: string[];
  clarification_reason?: string | null;
  requirements_spec?: RequirementsSpec | null;
  system_architecture?: SystemArchitecture | null;
  database_infra_design?: DatabaseInfraDesign | null;
  reviewer_feedback?: ArchitectureReview | null;
  final_report?: string | null;
  error?: string | null;
  metadata: Record<string, unknown>;
}

export interface ReportResponse {
  thread_id: string;
  project_id?: string | null;
  project_name: string;
  execution_status: string;
  is_mock: boolean;
  report_markdown: string;
  system_diagram_mermaid?: string | null;
  er_diagram_mermaid?: string | null;
  generated_at: string;
}
