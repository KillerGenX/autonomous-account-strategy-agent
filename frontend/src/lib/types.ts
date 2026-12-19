export type OutputLanguage = "id" | "en";
export type CurrencyCode = "IDR" | "USD";
export type ExecutionMode = "free_python" | "live_byok";
export type AudienceMode = "client" | "internal";
export type KycRiskRating = "Low Risk" | "Moderate Risk" | "High Scrutiny";
export type WebhookChannel = "slack" | "teams" | "discord" | "n8n" | "crm" | "custom";
export type RunStatus =
  | "IDLE"
  | "RUNNING"
  | "WAITING_APPROVAL"
  | "REVISION_REQUESTED"
  | "APPROVED"
  | "REJECTED"
  | "COMPLETED";

export interface AccountRecord {
  account_id: string;
  user_id: string;
  company_name: string;
  industry: string;
  website_url: string;
  objective: string;
  incumbent_competitor: string;
  output_language: OutputLanguage;
  currency: CurrencyCode;
  watchlist_enabled: boolean;
  notes: string;
  signal_count: number;
  delta_signal_count: number;
  latest_run_status: RunStatus;
  latest_readiness_score: number | null;
  latest_opportunity_idr: number;
  latest_run_version: number;
  latest_kyc_risk?: string | null;
  latest_footprint?: string | null;
  last_scanned_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CompanyProfile {
  company_name: string;
  inferred_industry: string;
  business_model: string;
  strategic_priorities: string[];
  regulatory_context: string[];
  likely_incumbent: string;
  recommended_wedge: string;
  search_queries: string[];
}

export interface KycProfile {
  legal_entity: string;
  ownership_status: string;
  stock_ticker: string;
  headquarters: string;
  core_business?: string;
  operational_scale: string;
  geographic_footprint: string;
  estimated_it_spend_tier: string;
  kyc_credit_risk: KycRiskRating;
  recommended_payment_terms: string;
  npwp_nib_compliance_note: string;
  capex_cycle: string;
  installed_tech_stack: string[];
  key_executives: string[];
  regulatory_mandates: string[];
  operational_challenges?: string[];
}

export interface SellerCompanyProfile {
  company_name: string;
  business_unit: string;
  tagline: string;
  core_offerings: string[];
  key_differentiators: string[];
  certifications_sla: string;
  presenter_team: string;
  updated_at?: string;
}

export interface SwotAnalysis {
  strengths: string[];
  weaknesses: string[];
  opportunities: string[];
  threats: string[];
}

export interface ActionPlanMilestone {
  phase: "Days 1-30" | "Days 31-60" | "Days 61-90";
  milestone: string;
  owner: string;
  deliverable: string;
  success_kpi: string;
}

export interface WatchRule {
  account_id: string;
  user_id: string;
  interval_hours: number;
  auto_webhook_on_delta: number;
  auto_refresh_strategy: number;
  last_run_at: string | null;
  next_run_at: string | null;
  last_result_summary: string;
  runs_executed: number;
}

export interface AutomationStatus {
  engine_running: boolean;
  active_schedules: number;
  total_autonomous_runs: number;
  rules: WatchRule[];
}

export interface PortfolioMetrics {
  total_accounts: number;
  total_opportunity_idr: number;
  avg_readiness_score: number | null;
  total_signals: number;
  total_deltas: number;
}

export interface SignalItem {
  signal_id: string;
  account_id: string;
  source_type: string;
  source_badge: string;
  title: string;
  url_or_file: string;
  page_ref: string;
  excerpt: string;
  category: string;
  confidence: number;
  is_delta: boolean;
  created_at: string;
}

export interface NodeTrace {
  node_id: string;
  node_name: string;
  status: "completed" | "waiting" | "looped" | "skipped" | "failed";
  started_at: string;
  duration_ms: number;
  summary: string;
  tools_used: string[];
  evidence_ids: string[];
}

export interface MeddpiccDimension {
  key: string;
  label: string;
  score: number;
  status: "Strong" | "Moderate" | "Gap";
  finding: string;
  next_action: string;
  evidence_refs: string[];
}

export interface MeddpiccScore {
  overall_score: number;
  qualification_tier: string;
  dimensions: MeddpiccDimension[];
}

export interface StakeholderPersona {
  role: string;
  title: string;
  influence: string;
  priorities: string[];
  pain_points: string[];
  value_hook: string;
  discovery_questions: string[];
  evidence_refs: string[];
}

export interface WhiteSpaceOpportunity {
  treatment: string;
  solution_name: string;
  matched_sku: string;
  pricing_source?: "catalog" | "ai_estimate";
  sizing_assumption?: string;
  billing_model: string;
  unit_count: number;
  unit_label: string;
  unit_otc_idr: number;
  unit_monthly_idr: number;
  contract_months: number;
  deal_value_idr: number;
  deal_value_usd: number;
  phase: string;
  rationale: string;
  evidence_refs: string[];
}

export interface RedTeamCritique {
  critique_id: string;
  persona: string;
  severity: "High" | "Medium" | "Low";
  challenge: string;
  counter_argument: string;
  landmine_question: string;
  resolved_in_revision: boolean;
}

export interface CompetitorBattlecard {
  incumbent_name: string;
  incumbent_strengths: string[];
  incumbent_vulnerabilities: string[];
  displacement_plays: string[];
  trap_questions: string[];
}

export interface PitchSlide {
  slide_number: number;
  layout: string;
  title: string;
  subtitle: string;
  key_metric_label: string;
  key_metric_value: string;
  bullets: string[];
  evidence_refs: string[];
  speaker_notes: string;
  visual_data: Record<string, unknown>;
}

export interface OutboundSequence {
  executive_email_subject: string;
  executive_email_body: string;
  linkedin_dm: string;
  whatsapp_brief: string;
}

export interface WebhookConfig {
  webhook_id: string;
  user_id: string;
  name: string;
  channel: WebhookChannel;
  target_url: string;
  simulate_delivery: boolean;
  enabled: boolean;
  created_at: string;
}

export interface WebhookDeliveryLog {
  delivery_id: string;
  webhook_id: string;
  webhook_name: string;
  channel: string;
  target_url: string;
  status: "delivered" | "simulated_ok" | "failed";
  http_status: number;
  latency_ms: number;
  payload_preview: Record<string, unknown>;
  response_message: string;
  timestamp: string;
}

export interface AuditLogEntry {
  log_id: string;
  account_id: string;
  run_id: string;
  actor: string;
  action: string;
  detail: string;
  timestamp: string;
}

export interface AgentRunState {
  run_id: string;
  account_id: string;
  version: number;
  status: RunStatus;
  execution_mode: ExecutionMode;
  llm_provider_used: string;
  llm_warning?: string;
  seller_company_name?: string;
  output_language: OutputLanguage;
  currency: CurrencyCode;
  readiness_score: number;
  revision_count: number;
  pii_redacted_count: number;
  field_intel_notes: string[];
  reviewer_note: string;
  node_traces: NodeTrace[];
  evidence_map: Record<
    string,
    { id: string; badge: string; title: string; excerpt: string; url_or_file: string; category: string }
  >;
  company_profile?: CompanyProfile | null;
  kyc_profile?: KycProfile | null;
  executive_summary: string;
  swot?: SwotAnalysis | null;
  mutual_action_plan?: ActionPlanMilestone[];
  payback_months?: number;
  meddpicc: MeddpiccScore | null;
  buying_committee: StakeholderPersona[];
  whitespace_opportunities: WhiteSpaceOpportunity[];
  total_opportunity_idr: number;
  total_opportunity_usd: number;
  cost_of_inaction_idr: number;
  cost_of_inaction_usd: number;
  cost_of_inaction_basis?: string;
  memory_sources_used?: string[];
  red_team_critiques: RedTeamCritique[];
  battlecard: CompetitorBattlecard | null;
  pitch_slides: PitchSlide[];
  discovery_playbook: Array<{
    persona: string;
    title: string;
    influence: string;
    opening_hook: string;
    must_ask_questions: string[];
    landmine_to_drop: string;
  }>;
  outbound_sequence: OutboundSequence | null;
  webhook_deliveries: WebhookDeliveryLog[];
  handoff_rfp_project_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface VaultSummary {
  user_id: string;
  default_provider: "gemini" | "vertex" | "openai";
  embedding_mode: "local_free" | "byok_api";
  has_gemini_key: boolean;
  gemini_key_masked: string;
  gemini_model: string;
  has_openai_key: boolean;
  openai_key_masked: string;
  openai_base_url: string;
  openai_model: string;
  has_vertex_key?: boolean;
  vertex_service_account_email?: string;
  vertex_project_id?: string;
  vertex_location?: string;
  vertex_model?: string;
  shared_suite_vault?: boolean;
}

export interface LearnedMemoryItem {
  memory_id: string;
  account_id: string;
  company_name: string;
  industry: string;
  memory_type: string;
  summary: string;
  created_at: string;
}

export interface SuiteSyncData {
  seller_profile?: SellerCompanyProfile;
  profile_sync_status?: string;
  rate_card_source: string;
  rate_card_count: number;
  rate_card: Array<{
    service_id: string;
    name: string;
    treatment: string;
    billing_model: string;
    uom: string;
    otc_idr: number;
    mrc_idr: number;
    margin_pct: number;
    notes?: string;
  }>;
  kb_source: string;
  kb_count: number;
  kb_documents: Array<{
    doc_id: string;
    filename: string;
    source_type: string;
    page_count: number;
    chunk_count: number;
    embedding_mode: string;
    preview?: string;
  }>;
  memory_sync_status?: string;
  memories_count?: number;
  memories?: LearnedMemoryItem[];
}

export interface ToastItem {
  id: string;
  type: "success" | "error" | "info";
  message: string;
}
