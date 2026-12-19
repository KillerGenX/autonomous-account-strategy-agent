"""Strict Pydantic v2 schemas for AccountPilot v3.0 — Enterprise Account Strategy Workstation."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

OutputLanguage = Literal["id", "en"]
CurrencyCode = Literal["IDR", "USD"]
ExecutionMode = Literal["free_python", "live_byok"]
AudienceMode = Literal["client", "internal"]
KycRiskRating = Literal["Low Risk", "Moderate Risk", "High Scrutiny"]
WebhookChannel = Literal["slack", "teams", "discord", "n8n", "crm", "custom"]
SignalSourceType = Literal[
    "web_search",
    "news_rss",
    "url_scrape",
    "document",
    "field_intel",
    "rate_card",
    "rag_kb",
]
SignalCategory = Literal[
    "expansion",
    "financial",
    "regulation",
    "tech_stack",
    "pain_point",
    "leadership",
    "competitor",
]
RunStatus = Literal[
    "IDLE",
    "RUNNING",
    "WAITING_APPROVAL",
    "REVISION_REQUESTED",
    "APPROVED",
    "REJECTED",
    "COMPLETED",
]
TreatmentType = Literal[
    "Connectivity",
    "Cloud & DC",
    "ICT Service",
    "License Software",
    "Hardware / CPE",
]


class AutopilotLaunchRequest(BaseModel):
    """Zero-friction 1-box launchpad: user enters just a company name (plus optional hint)."""

    target_prompt: str = Field(..., min_length=2, max_length=260)
    notes: str = Field(default="", max_length=6000)
    website_url: str = Field(default="", max_length=300)
    execution_mode: ExecutionMode = "free_python"
    output_language: OutputLanguage = "id"
    currency: CurrencyCode = "IDR"
    watch_interval_hours: int = Field(default=24, ge=0, le=168)


class AccountCreateRequest(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=200)
    industry: str = Field(default="Auto-Detect by AI", max_length=160)
    website_url: str = Field(default="", max_length=300)
    objective: str = Field(default="", max_length=600)
    incumbent_competitor: str = Field(default="", max_length=400)
    output_language: OutputLanguage = "id"
    currency: CurrencyCode = "IDR"
    watchlist_enabled: bool = True
    notes: str = Field(default="", max_length=6000)


class AccountUpdateRequest(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=200)
    industry: str | None = Field(default=None, max_length=160)
    website_url: str | None = Field(default=None, max_length=300)
    objective: str | None = Field(default=None, max_length=600)
    incumbent_competitor: str | None = Field(default=None, max_length=400)
    output_language: OutputLanguage | None = None
    currency: CurrencyCode | None = None
    watchlist_enabled: bool | None = None
    notes: str | None = Field(default=None, max_length=6000)


class WatchScheduleRequest(BaseModel):
    interval_hours: int = Field(default=24, ge=0, le=168)
    auto_webhook_on_delta: bool = True
    auto_refresh_strategy: bool = False


class CompanyProfile(BaseModel):
    company_name: str
    inferred_industry: str
    business_model: str
    strategic_priorities: list[str] = Field(default_factory=list)
    regulatory_context: list[str] = Field(default_factory=list)
    likely_incumbent: str
    recommended_wedge: str
    search_queries: list[str] = Field(default_factory=list)


class KycProfile(BaseModel):
    """Enterprise Corporate KYC, Ownership, Operational Scale & Credit Risk Snapshot."""

    legal_entity: str
    ownership_status: str
    stock_ticker: str = ""
    headquarters: str
    core_business: str = ""
    operational_scale: str
    geographic_footprint: str
    estimated_it_spend_tier: str
    kyc_credit_risk: KycRiskRating = "Low Risk"
    recommended_payment_terms: str
    npwp_nib_compliance_note: str
    capex_cycle: str
    installed_tech_stack: list[str] = Field(default_factory=list)
    key_executives: list[str] = Field(default_factory=list)
    regulatory_mandates: list[str] = Field(default_factory=list)
    operational_challenges: list[str] = Field(default_factory=list)


class SellerCompanyProfile(BaseModel):
    """User's own company context (where the Solution Architect works) used to tailor sizing & pitch decks."""

    company_name: str = ""
    business_unit: str = ""
    tagline: str = ""
    core_offerings: list[str] = Field(default_factory=list)
    key_differentiators: list[str] = Field(default_factory=list)
    certifications_sla: str = ""
    presenter_team: str = "Tim Enterprise Solution"
    updated_at: str = ""


class SellerCompanyResearchRequest(BaseModel):
    """1-box AI Auto-Research for My Company — type company name, AI fills profile & starter SKUs."""

    company_name: str = Field(..., min_length=2, max_length=160)
    website_url: str = Field(default="", max_length=300)
    notes: str = Field(default="", max_length=2000)


class SellerCatalogItemCreate(BaseModel):
    service_id: str = ""
    name: str = Field(..., min_length=2, max_length=160)
    treatment: TreatmentType = "Connectivity"
    billing_model: str = "OTC+MRC"
    uom: str = "Site / Bulan"
    otc_idr: float = Field(default=0.0, ge=0)
    mrc_idr: float = Field(default=0.0, ge=0)
    margin_pct: float = Field(default=35.0, ge=0, le=100)
    notes: str = ""


class SizingOverrideItem(BaseModel):
    index: int = Field(..., ge=0, le=20)
    unit_count: float = Field(..., gt=0, le=2000)
    unit_monthly_idr: float | None = Field(default=None, ge=0)
    unit_otc_idr: float | None = Field(default=None, ge=0)


class SizingOverrideRequest(BaseModel):
    items: list[SizingOverrideItem] = Field(..., min_length=1, max_length=20)


class DealBuilderItem(BaseModel):
    treatment: TreatmentType = "ICT Service"
    solution_name: str = Field(..., min_length=2, max_length=160)
    matched_sku: str = ""
    pricing_source: Literal["catalog", "ai_estimate"] = "catalog"
    billing_model: str = "OTC+MRC"
    unit_count: float = Field(default=1.0, gt=0, le=5000)
    unit_label: str = "Unit"
    unit_otc_idr: float = Field(default=0.0, ge=0)
    unit_monthly_idr: float = Field(default=0.0, ge=0)
    phase: str = "Core Scale (3-12m)"
    rationale: str = ""
    sizing_assumption: str = ""


class DealBuilderSaveRequest(BaseModel):
    contract_months: int = Field(default=36, ge=1, le=120)
    items: list[DealBuilderItem] = Field(..., min_length=1, max_length=20)


class CatalogBulkSaveRequest(BaseModel):
    items: list[SellerCatalogItemCreate] = Field(..., min_length=1, max_length=100)


class CatalogExtractTextRequest(BaseModel):
    text: str = Field(..., min_length=10, max_length=40000)
    source_name: str = Field(default="Pasted Quotation", max_length=120)


class KbSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=300)
    top_k: int = Field(default=6, ge=1, le=20)


class SwotAnalysis(BaseModel):
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    opportunities: list[str] = Field(default_factory=list)
    threats: list[str] = Field(default_factory=list)


class ActionPlanMilestone(BaseModel):
    phase: Literal["Days 1-30", "Days 31-60", "Days 61-90"]
    milestone: str
    owner: str
    deliverable: str
    success_kpi: str


class SignalItem(BaseModel):
    signal_id: str
    account_id: str
    source_type: SignalSourceType
    source_badge: str
    title: str
    url_or_file: str = ""
    page_ref: str = ""
    excerpt: str
    category: SignalCategory
    confidence: float = Field(default=0.82, ge=0.0, le=1.0)
    is_delta: bool = False
    created_at: str


class WebSearchRequest(BaseModel):
    query: str = Field(default="", max_length=240)
    max_results: int = Field(default=6, ge=1, le=15)
    include_news_rss: bool = True


class UrlScrapeRequest(BaseModel):
    urls: list[str] = Field(..., min_length=1, max_length=10)


class PasteIntelRequest(BaseModel):
    title: str = Field(default="Field Intel / Meeting Notes", max_length=160)
    content: str = Field(..., min_length=10, max_length=25000)
    source_type: Literal["field_intel", "document"] = "field_intel"


class AgentRunRequest(BaseModel):
    execution_mode: ExecutionMode = "free_python"
    output_language: OutputLanguage | None = None
    currency: CurrencyCode | None = None
    incumbent_competitor: str | None = None
    focus_objective: str | None = None
    field_intel_override: str = ""
    auto_osint: bool = True


class HitlDecisionRequest(BaseModel):
    decision: Literal["approve", "revise", "reject"]
    reviewer_note: str = ""
    field_intel_injection: str = ""
    dispatch_webhooks: bool = True
    webhook_ids: list[str] = Field(default_factory=list)


class NodeTrace(BaseModel):
    node_id: str
    node_name: str
    status: Literal["completed", "waiting", "looped", "skipped", "failed"]
    started_at: str
    duration_ms: int
    summary: str
    tools_used: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class MeddpiccDimension(BaseModel):
    key: str
    label: str
    score: int = Field(..., ge=0, le=100)
    status: Literal["Strong", "Moderate", "Gap"]
    finding: str
    next_action: str
    evidence_refs: list[str] = Field(default_factory=list)


class MeddpiccScore(BaseModel):
    overall_score: int = Field(..., ge=0, le=100)
    qualification_tier: Literal["Executive Ready", "Active Discovery", "Early Intelligence"]
    dimensions: list[MeddpiccDimension]


class StakeholderPersona(BaseModel):
    role: str
    title: str
    influence: Literal[
        "Economic Buyer",
        "Technical Champion",
        "Security Gatekeeper",
        "Commercial Gatekeeper",
        "Operational Sponsor",
    ]
    priorities: list[str]
    pain_points: list[str]
    value_hook: str
    discovery_questions: list[str]
    evidence_refs: list[str] = Field(default_factory=list)


class WhiteSpaceOpportunity(BaseModel):
    treatment: TreatmentType
    solution_name: str
    matched_sku: str = ""
    pricing_source: Literal["catalog", "ai_estimate"] = "ai_estimate"
    sizing_assumption: str = ""
    billing_model: str = "OTC+MRC"
    unit_count: float = 1.0
    unit_label: str = "Unit"
    unit_otc_idr: float = 0.0
    unit_monthly_idr: float = 0.0
    contract_months: int = 36
    deal_value_idr: float
    deal_value_usd: float
    phase: Literal["Quick Win (0-90d)", "Core Scale (3-12m)", "Strategic Expansion (12-36m)"]
    rationale: str
    evidence_refs: list[str] = Field(default_factory=list)


class RedTeamCritique(BaseModel):
    critique_id: str
    persona: str
    severity: Literal["High", "Medium", "Low"]
    challenge: str
    counter_argument: str
    landmine_question: str
    resolved_in_revision: bool = True


class CompetitorBattlecard(BaseModel):
    incumbent_name: str
    incumbent_strengths: list[str]
    incumbent_vulnerabilities: list[str]
    displacement_plays: list[str]
    trap_questions: list[str]


class PitchSlide(BaseModel):
    slide_number: int
    layout: Literal["cover", "kyc", "signals", "pain_coi", "architecture", "commercial", "battlecard", "roadmap"]
    title: str
    subtitle: str
    key_metric_label: str = ""
    key_metric_value: str = ""
    bullets: list[str]
    evidence_refs: list[str] = Field(default_factory=list)
    speaker_notes: str = ""
    visual_data: dict[str, Any] = Field(default_factory=dict)


class OutboundSequence(BaseModel):
    executive_email_subject: str
    executive_email_body: str
    linkedin_dm: str
    whatsapp_brief: str


class WebhookCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    channel: WebhookChannel = "slack"
    target_url: str = Field(default="https://hooks.sandbox.local/account-pilot", max_length=500)
    simulate_delivery: bool = True
    enabled: bool = True


class WebhookConfig(BaseModel):
    webhook_id: str
    user_id: str
    name: str
    channel: WebhookChannel
    target_url: str
    simulate_delivery: bool
    enabled: bool
    created_at: str


class WebhookDeliveryLog(BaseModel):
    delivery_id: str
    webhook_id: str
    webhook_name: str
    channel: str
    target_url: str
    status: Literal["delivered", "simulated_ok", "failed"]
    http_status: int
    latency_ms: int
    payload_preview: dict[str, Any]
    response_message: str
    timestamp: str


class AuditLogEntry(BaseModel):
    log_id: str
    account_id: str
    run_id: str
    actor: str
    action: str
    detail: str
    timestamp: str


class AgentRunState(BaseModel):
    run_id: str
    account_id: str
    version: int
    status: RunStatus
    execution_mode: ExecutionMode
    llm_provider_used: str = "deterministic-python"
    llm_warning: str = ""
    seller_company_name: str = ""
    output_language: OutputLanguage = "id"
    currency: CurrencyCode = "IDR"
    readiness_score: int = 0
    revision_count: int = 0
    pii_redacted_count: int = 0
    field_intel_notes: list[str] = Field(default_factory=list)
    reviewer_note: str = ""
    node_traces: list[NodeTrace] = Field(default_factory=list)
    evidence_map: dict[str, dict[str, str]] = Field(default_factory=dict)
    company_profile: CompanyProfile | None = None
    kyc_profile: KycProfile | None = None
    executive_summary: str = ""
    swot: SwotAnalysis | None = None
    mutual_action_plan: list[ActionPlanMilestone] = Field(default_factory=list)
    payback_months: int = 14
    meddpicc: MeddpiccScore | None = None
    buying_committee: list[StakeholderPersona] = Field(default_factory=list)
    whitespace_opportunities: list[WhiteSpaceOpportunity] = Field(default_factory=list)
    total_opportunity_idr: float = 0.0
    total_opportunity_usd: float = 0.0
    cost_of_inaction_idr: float = 0.0
    cost_of_inaction_usd: float = 0.0
    cost_of_inaction_basis: str = ""
    memory_sources_used: list[str] = Field(default_factory=list)
    red_team_critiques: list[RedTeamCritique] = Field(default_factory=list)
    battlecard: CompetitorBattlecard | None = None
    pitch_slides: list[PitchSlide] = Field(default_factory=list)
    discovery_playbook: list[dict[str, Any]] = Field(default_factory=list)
    outbound_sequence: OutboundSequence | None = None
    webhook_deliveries: list[WebhookDeliveryLog] = Field(default_factory=list)
    handoff_rfp_project_id: str | None = None
    created_at: str
    updated_at: str


class AccountRecord(BaseModel):
    account_id: str
    user_id: str
    company_name: str
    industry: str
    website_url: str
    objective: str
    incumbent_competitor: str
    output_language: OutputLanguage
    currency: CurrencyCode
    watchlist_enabled: bool
    notes: str
    signal_count: int = 0
    delta_signal_count: int = 0
    latest_run_status: RunStatus = "IDLE"
    latest_readiness_score: int | None = None
    latest_opportunity_idr: float = 0.0
    latest_run_version: int = 0
    latest_kyc_risk: str | None = None
    latest_footprint: str | None = None
    last_scanned_at: str | None = None
    created_at: str
    updated_at: str


class ByokVaultSaveRequest(BaseModel):
    default_provider: Literal["gemini", "vertex", "openai"] = "gemini"
    embedding_mode: Literal["local_free", "byok_api"] = "local_free"
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    gemini_model: str | None = None
    openai_model: str | None = None
    vertex_service_account_json: str | None = None
    vertex_project_id: str | None = None
    vertex_location: str | None = None
    vertex_model: str | None = None


class VaultModelScanRequest(BaseModel):
    provider: Literal["gemini", "vertex", "openai"] = "gemini"
    api_key: str | None = None
    openai_base_url: str | None = None
    vertex_service_account_json: str | None = None
    vertex_project_id: str | None = None
    vertex_location: str | None = None


class WatchlistScanResponse(BaseModel):
    account_id: str
    company_name: str
    new_signals_found: int
    total_signals: int
    strategy_refresh_recommended: bool
    summary: str
    signals: list[SignalItem]


class HandoffResponse(BaseModel):
    account_id: str
    rfp_project_id: str
    synced_to_supabase: bool
    target_table: str
    handoff_payload: dict[str, Any]
    message: str
