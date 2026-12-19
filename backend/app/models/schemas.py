"""Strict Pydantic v2 schemas for AccountPilot Autonomous Account Strategy Agent."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

OutputLanguage = Literal["id", "en"]
CurrencyCode = Literal["IDR", "USD"]
ExecutionMode = Literal["free_python", "live_byok"]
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


class AccountCreateRequest(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=160)
    industry: str = Field(default="Banking & Financial Services", max_length=100)
    website_url: str = Field(default="", max_length=300)
    objective: str = Field(default="Account Expansion & Modernization", max_length=240)
    incumbent_competitor: str = Field(default="Hyperscaler Direct & Legacy Telco", max_length=160)
    output_language: OutputLanguage = "id"
    currency: CurrencyCode = "IDR"
    watchlist_enabled: bool = True
    notes: str = Field(default="", max_length=4000)


class AccountUpdateRequest(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=160)
    industry: str | None = Field(default=None, max_length=100)
    website_url: str | None = Field(default=None, max_length=300)
    objective: str | None = Field(default=None, max_length=240)
    incumbent_competitor: str | None = Field(default=None, max_length=160)
    output_language: OutputLanguage | None = None
    currency: CurrencyCode | None = None
    watchlist_enabled: bool | None = None
    notes: str | None = Field(default=None, max_length=4000)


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
    auto_osint: bool = False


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
    influence: Literal["Economic Buyer", "Technical Champion", "Security Gatekeeper", "Commercial Gatekeeper", "Operational Sponsor"]
    priorities: list[str]
    pain_points: list[str]
    value_hook: str
    discovery_questions: list[str]
    evidence_refs: list[str] = Field(default_factory=list)


class WhiteSpaceOpportunity(BaseModel):
    treatment: TreatmentType
    solution_name: str
    matched_sku: str = ""
    billing_model: str = "OTC+MRC"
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
    layout: Literal["cover", "signals", "pain_coi", "architecture", "commercial", "battlecard", "roadmap"]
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
    channel: Literal["slack", "teams", "crm", "custom"] = "slack"
    target_url: str = Field(default="https://hooks.sandbox.local/account-pilot", max_length=500)
    simulate_delivery: bool = True
    enabled: bool = True


class WebhookConfig(BaseModel):
    webhook_id: str
    user_id: str
    name: str
    channel: Literal["slack", "teams", "crm", "custom"]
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
    output_language: OutputLanguage = "id"
    currency: CurrencyCode = "IDR"
    readiness_score: int = 0
    revision_count: int = 0
    pii_redacted_count: int = 0
    field_intel_notes: list[str] = Field(default_factory=list)
    reviewer_note: str = ""
    node_traces: list[NodeTrace] = Field(default_factory=list)
    evidence_map: dict[str, dict[str, str]] = Field(default_factory=dict)
    executive_summary: str = ""
    meddpicc: MeddpiccScore | None = None
    buying_committee: list[StakeholderPersona] = Field(default_factory=list)
    whitespace_opportunities: list[WhiteSpaceOpportunity] = Field(default_factory=list)
    total_opportunity_idr: float = 0.0
    total_opportunity_usd: float = 0.0
    cost_of_inaction_idr: float = 0.0
    cost_of_inaction_usd: float = 0.0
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
    last_scanned_at: str | None = None
    created_at: str
    updated_at: str


class ByokVaultSaveRequest(BaseModel):
    default_provider: Literal["gemini", "openai"] = "gemini"
    embedding_mode: Literal["local_free", "byok_api"] = "local_free"
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    gemini_model: str | None = None
    openai_model: str | None = None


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
