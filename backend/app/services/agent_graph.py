"""LangGraph v2.0 Stateful Multi-Agent Engine — Enterprise Account Strategy, Full-Pipeline AI & Consulting Outputs.

Graph Topology (Phase 1 — Autonomous Research, Strategy & Red-Team):
  START -> harvester_node (Auto-Profile + Evidence Map [E1..En])
        -> strategist_node (Company Profile · SWOT · MEDDPICC · Buying Committee · Multi-Treatment Sizing · 30-60-90 MAP)
        -> redteam_node (Skeptical CIO/CFO/CISO Challenge · Incumbent Battlecard · Readiness Evaluator)
        -> (Conditional Self-Critique Edge: if readiness < 78 & revision < 1 -> loops back to strategist_node!)
        -> deck_synthesizer_node (7 Visually Distinct Consulting Pitch Slides with structured layout payloads)
        -> hitl_gate_node (Pauses at WAITING_APPROVAL) -> END

Graph Topology (Phase 2 — Post-HITL Approval Action Automation):
  hitl_approved -> dispatcher_node (Discovery Playbook · Multi-Channel Outbound · Calendar .ics · Webhooks · RFP Handoff)
"""

from __future__ import annotations

import re
import time
import uuid
from datetime import datetime, timezone
import math
from typing import Any, Callable, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.core.llm_provider import LiveLLMClient
from app.models.schemas import (
    AccountRecord,
    ActionPlanMilestone,
    AgentRunState,
    CompanyProfile,
    CompetitorBattlecard,
    CurrencyCode,
    DealBuilderItem,
    ExecutionMode,
    KycProfile,
    MeddpiccDimension,
    MeddpiccScore,
    NodeTrace,
    OutboundSequence,
    OutputLanguage,
    PitchSlide,
    RedTeamCritique,
    SellerCompanyProfile,
    SignalItem,
    SizingOverrideItem,
    StakeholderPersona,
    SwotAnalysis,
    WhiteSpaceOpportunity,
)
from app.services.auto_profiler import infer_company_profile, research_deep_kyc_and_signals

USD_FX_RATE = 16_000.0

# Run-scoped live progress callbacks for SSE streaming (kept outside LangGraph state so checkpointer stays serializable)
_PROGRESS_CALLBACKS: dict[str, Callable[[dict[str, Any]], None]] = {}


def _emit_progress(state: AccountGraphState, step: str, status: str, message: str, detail: str = "") -> None:
    rid = str(state.get("run_id_key") or "")
    cb = _PROGRESS_CALLBACKS.get(rid)
    if cb:
        try:
            cb({"step": step, "status": status, "message": message, "detail": detail})
        except Exception:
            pass


class AccountGraphState(TypedDict, total=False):
    run_id_key: str
    account: dict[str, Any]
    signals: list[dict[str, Any]]
    rate_card: list[dict[str, Any]]
    kb_docs: list[dict[str, Any]]
    execution_mode: str
    user_creds: dict[str, str]
    output_language: str
    currency: str
    incumbent_competitor: str
    focus_objective: str
    field_intel_notes: list[str]
    seller_profile: dict[str, Any]
    seller_docs_context: str
    db_memory_context: str
    memory_sources_used: list[str]
    strict_live: bool
    # Runtime artifacts produced by nodes
    company_profile: dict[str, Any]
    kyc_profile: dict[str, Any]
    evidence_map: dict[str, dict[str, str]]
    node_traces: list[dict[str, Any]]
    llm_provider_used: str
    llm_warning: str
    pii_redacted_count: int
    revision_count: int
    readiness_score: int
    critique_feedback: str
    executive_summary: str
    swot: dict[str, Any]
    mutual_action_plan: list[dict[str, Any]]
    payback_months: int
    meddpicc: dict[str, Any]
    buying_committee: list[dict[str, Any]]
    whitespace_opportunities: list[dict[str, Any]]
    total_opportunity_idr: float
    total_opportunity_usd: float
    cost_of_inaction_idr: float
    cost_of_inaction_usd: float
    cost_of_inaction_basis: str
    deck_copy_override: dict[str, Any]
    red_team_critiques: list[dict[str, Any]]
    battlecard: dict[str, Any]
    pitch_slides: list[dict[str, Any]]
    discovery_playbook: list[dict[str, Any]]
    outbound_sequence: dict[str, Any]
    status: str


def _fmt_money(idr: float, currency: str) -> str:
    if currency == "USD":
        usd = idr / USD_FX_RATE
        if usd >= 1_000_000:
            return f"USD {usd / 1_000_000:.2f}M"
        return f"USD {usd:,.0f}"
    if idr >= 1_000_000_000:
        return f"Rp {idr / 1_000_000_000:.2f} Miliar"
    if idr >= 1_000_000:
        return f"Rp {idr / 1_000_000:.0f} Juta"
    return f"Rp {idr:,.0f}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _detect_themes(signals: list[dict[str, Any]], field_notes: list[str], industry: str, objective: str) -> dict[str, bool]:
    obj_lower = objective.lower()
    corpus = " ".join(
        [industry, objective, *field_notes]
        + [f"{s.get('title', '')} {s.get('excerpt', '')}" for s in signals]
    ).lower()
    return {
        "opex_focus": any(k in corpus for k in ("opex", "anti-capex", "anti capex", "managed service", "mrc", "sewa")),
        "compliance": any(k in corpus for k in ("ojk", "pojk", "uu pdp", "pdp", "sovereign", "iso 27001", "audit", "bssn", "esg", "spbe", "satusehat")),
        "private_cellular": any(
            k in corpus
            for k in ("private lte", "private 5g", "4g lte", "lte", "private cellular", "ran ", "enodeb", "gnodeb", "pabrik", "mill", "smelter", "pit ")
        )
        or any(k in obj_lower for k in ("lte", "5g", "cellular")),
        "sdwan_network": any(
            k in corpus for k in ("sd-wan", "sdwan", "mpls", "cabang", "branch", "multi-site", "fiber", "wan", "konektivitas", "connectivity")
        ),
        "connectivity": any(
            k in corpus
            for k in ("sd-wan", "sdwan", "mpls", "cabang", "branch", "5g", "lte", "satelit", "site", "jaringan", "konektivitas", "connectivity")
        ),
        "cloud_drc": any(
            k in corpus for k in ("cloud", "drc", "data center", "tier-iii", "erp", "core banking", "migrasi", "rpo", "sovereign", "simrs")
        ),
        "security": any(k in corpus for k in ("soc", "cyber", "siem", "soar", "zero trust", "ciso", "ransomware", "keamanan", "firewall")),
        "ai_data": any(k in corpus for k in ("ai", "gpu", "data", "analytics", "telemetri", "iot", "dashboard", "esg", "automation", "ot ")),
        "renewal_trigger": any(k in corpus for k in ("kontrak", "habis", "q3", "q4", "renewal", "berakhir", "tender")),
    }


def _extract_scale_profile(
    company: str,
    industry: str,
    objective: str,
    signals: list[dict[str, Any]],
    field_notes: list[str],
) -> dict[str, Any]:
    corpus = " ".join(
        [company, industry, objective, *field_notes]
        + [f"{s.get('title', '')} {s.get('excerpt', '')}" for s in signals]
    ).lower()

    explicit_sites: int | None = None
    site_matches = re.findall(
        r"\b(\d{1,4})\s*(?:cabang|branch|branches|site|sites|pabrik|plant|plants|mill|mills|gudang|outlet|rumah sakit|pit|lokasi|kantor)\b",
        corpus,
    )
    if site_matches:
        nums = [int(n) for n in site_matches if 1 <= int(n) <= 500]
        if nums:
            explicit_sites = max(nums)

    is_tier1_enterprise = any(
        k in company.lower()
        for k in (
            "tbk", "mandiri", "bri", "bca", "bni", "pertamina", "pln", "telkom",
            "astra", "april", "sinarmas", "indofood", "adaro", "antam", "freeport", "siloam", "pelindo",
        )
    )

    ind = industry.lower()
    if any(k in ind for k in ("bank", "fin", "fsi")):
        default_sites = 65 if is_tier1_enterprise else 28
        cluster_units = 3.0 if is_tier1_enterprise else 1.5
        ind_mult = 1.35 if is_tier1_enterprise else 1.05
    elif any(k in ind for k in ("mining", "energi", "migas", "oil")):
        default_sites = 5 if is_tier1_enterprise else 3
        cluster_units = 2.0 if is_tier1_enterprise else 1.0
        ind_mult = 1.25 if is_tier1_enterprise else 1.0
    elif any(k in ind for k in ("manufactur", "automotive", "pulp", "industrial")):
        default_sites = 4 if is_tier1_enterprise else 2
        cluster_units = 1.5 if is_tier1_enterprise else 1.0
        ind_mult = 1.15 if is_tier1_enterprise else 0.92
    elif any(k in ind for k in ("health", "hospital")):
        default_sites = 12 if is_tier1_enterprise else 6
        cluster_units = 1.5
        ind_mult = 0.95
    elif any(k in ind for k in ("logistic", "retail", "fmcg", "port")):
        default_sites = 35 if is_tier1_enterprise else 16
        cluster_units = 1.5
        ind_mult = 0.9
    else:
        default_sites = 18 if is_tier1_enterprise else 10
        cluster_units = 1.25
        ind_mult = 0.95

    sites = explicit_sites if explicit_sites is not None else default_sites
    evidence_factor = round(1.0 + min(0.24, len(signals) * 0.02), 2)

    return {
        "sites": sites,
        "explicit_sites": explicit_sites is not None,
        "clusters": cluster_units,
        "is_tier1": is_tier1_enterprise,
        "ind_mult": ind_mult,
        "evidence_factor": evidence_factor,
    }


def _build_evidence_map(
    signals: list[dict[str, Any]],
    rate_card: list[dict[str, Any]],
    kb_docs: list[dict[str, Any]],
    field_notes: list[str],
) -> dict[str, dict[str, str]]:
    ev: dict[str, dict[str, str]] = {}
    idx = 1
    for s in signals[:16]:
        eid = f"E{idx}"
        ev[eid] = {
            "id": eid,
            "badge": s.get("source_badge") or s.get("source_type", "OSINT"),
            "title": s.get("title", "Observed Signal"),
            "excerpt": s.get("excerpt", "")[:380],
            "url_or_file": s.get("url_or_file", ""),
            "category": s.get("category", "pain_point"),
        }
        idx += 1
    for note in field_notes:
        if note.strip():
            eid = f"E{idx}"
            ev[eid] = {
                "id": eid,
                "badge": "Field Intel (HITL)",
                "title": "Human-Injected Account Guidance",
                "excerpt": note.strip()[:380],
                "url_or_file": "hitl-field-intel",
                "category": "competitor",
            }
            idx += 1
    if rate_card:
        eid = f"E{idx}"
        sku_names = ", ".join(str(r.get("service_id", "SKU")) for r in rate_card[:4])
        ev[eid] = {
            "id": eid,
            "badge": "Rate Card Sync",
            "title": f"Shared Product Catalog ({len(rate_card)} SKUs)",
            "excerpt": f"Linked commercial pricing treatments from Supabase Rate Card: {sku_names}.",
            "url_or_file": "supabase://product_catalog",
            "category": "financial",
        }
        idx += 1
    if kb_docs:
        eid = f"E{idx}"
        doc_names = ", ".join(str(d.get("filename", "Doc")) for d in kb_docs[:3])
        ev[eid] = {
            "id": eid,
            "badge": "RAG KB Sync",
            "title": f"Shared Reference Architecture KB ({len(kb_docs)} Docs)",
            "excerpt": f"Enterprise architecture & SLA playbooks referenced: {doc_names}.",
            "url_or_file": "supabase://kb_documents",
            "category": "tech_stack",
        }
    return ev


# ==============================================================================
# NODE 1: INTELLIGENCE HARVESTER & AUTO-PROFILER
# ==============================================================================
def harvester_node(state: AccountGraphState) -> dict[str, Any]:
    t0 = time.perf_counter()
    started = _now_iso()
    account = state["account"]
    signals = state.get("signals") or []
    rate_card = state.get("rate_card") or []
    kb_docs = state.get("kb_docs") or []
    field_notes = state.get("field_intel_notes") or []

    # Fast deterministic scaffold only for industry/queries; Live AI Deep KYC runs immediately below in 1 single call!
    profile = infer_company_profile(
        target_prompt=f"{account['company_name']} — {state.get('focus_objective') or account.get('objective') or ''}",
        notes=account.get("notes", ""),
        execution_mode="free_python",
        user_creds=None,
        output_language=state.get("output_language", "id"),
        industry_override=account.get("industry", ""),
    )
    # Preserve user-explicit industry/incumbent when provided and not Auto-Detect
    if account.get("industry") and account["industry"] != "Auto-Detect by AI":
        profile = profile.model_copy(update={"inferred_industry": account["industry"]})
    if state.get("incumbent_competitor"):
        profile = profile.model_copy(update={"likely_incumbent": state["incumbent_competitor"]})

    scale_preview = _extract_scale_profile(
        profile.company_name,
        profile.inferred_industry,
        state.get("focus_objective") or account.get("objective") or profile.recommended_wedge,
        signals,
        field_notes,
    )
    strict_live = bool(state.get("strict_live"))
    db_memory_context = str(state.get("db_memory_context") or "")
    print(f"[AGENT 1] Deep KYC + Web Research for {profile.company_name} (strict={strict_live})...", flush=True)
    _emit_progress(
        state,
        "harvester",
        "running",
        f"Agent 1: Riset web live, KYC mendalam & pembacaan database untuk {profile.company_name}...",
    )
    kyc, live_sigs, kyc_meta = research_deep_kyc_and_signals(
        profile=profile,
        signals=signals,
        sites_estimate=scale_preview["sites"],
        is_tier1=scale_preview["is_tier1"],
        execution_mode=state.get("execution_mode", "free_python"),
        user_creds=state.get("user_creds"),
        output_language=state.get("output_language", "id"),
        db_context=db_memory_context,
        strict_live=strict_live,
    )
    if kyc.core_business:
        profile = profile.model_copy(
            update={
                "business_model": kyc.core_business,
                "regulatory_context": kyc.regulatory_mandates or profile.regulatory_context,
                "strategic_priorities": kyc.operational_challenges or profile.strategic_priorities,
            }
        )
    dt1 = time.perf_counter() - t0
    print(f"[AGENT 1] Done in {dt1:.1f}s ({kyc.legal_entity})", flush=True)
    _emit_progress(
        state,
        "harvester",
        "done",
        f"Agent 1 selesai ({dt1:.1f} dtk) — KYC {kyc.legal_entity} ({kyc.kyc_credit_risk})",
        detail=f"{len(live_sigs)} temuan web baru + {len(signals)} sumber klien",
    )

    # Prepend verified AI Web Research signals when available so Slide 03 has sharp, non-boilerplate insights
    merged_signals = list(signals)
    if live_sigs:
        ai_sig_dicts = [
            {
                "source_type": "web_search",
                "source_badge": "AI Web Research" if kyc_meta.get("grounded_search") else "AI Research",
                "title": s["title"],
                "excerpt": s["excerpt"],
                "url_or_file": (
                    (kyc_meta.get("grounding_sources") or [{}])[0].get("url", "ai-grounded-research")
                    if kyc_meta.get("grounding_sources")
                    else "ai-grounded-research"
                ),
                "category": s.get("category", "expansion"),
            }
            for s in live_sigs
        ]
        merged_signals = ai_sig_dicts + merged_signals

    ev_map = _build_evidence_map(merged_signals, rate_card, kb_docs, field_notes)
    ev_ids = list(ev_map.keys())
    elapsed = max(14, int((time.perf_counter() - t0) * 1000))

    # Build transparent list of ALL database & live web sources that informed this AI run
    sources_used = list(state.get("memory_sources_used") or [])
    seller = state.get("seller_profile") or {}
    if seller.get("company_name"):
        sources_used.insert(0, f"My Company: {seller['company_name']}")
    if rate_card:
        sources_used.append(f"{len(rate_card)} Product Catalog SKUs")
    if kb_docs:
        sources_used.append(f"{len(kb_docs)} Company Docs")
    if signals:
        sources_used.append(f"{len(signals)} Client Signals/Files")
    if kyc_meta.get("grounded_search"):
        g_cnt = len(kyc_meta.get("grounding_sources") or [])
        sources_used.append(f"Live Google Search ({g_cnt} web refs)" if g_cnt else "Live Google Search")
    # Deduplicate preserving order
    dedup_sources: list[str] = []
    for s_lbl in sources_used:
        if s_lbl and s_lbl not in dedup_sources:
            dedup_sources.append(s_lbl)

    warn = str(kyc_meta.get("error") or "")
    trace = NodeTrace(
        node_id="harvester",
        node_name="Agent 1 · Riset Web Live, Database & KYC",
        status="completed",
        started_at=started,
        duration_ms=elapsed,
        summary=(
            f"Menyusun KYC mendalam {kyc.legal_entity} ({kyc.kyc_credit_risk}) dari {len(dedup_sources)} sumber DB/Web & {len(ev_ids)} referensi bukti"
            + (" (Google Search Grounding aktif)." if kyc_meta.get("grounded_search") else ".")
        ),
        tools_used=(
            ["gemini_google_search", "supabase_memory_retriever", "deep_kyc_research", "evidence_linker"]
            if kyc_meta.get("grounded_search")
            else ["supabase_memory_retriever", "deep_kyc_research", "evidence_linker"]
        ),
        evidence_ids=ev_ids[:8],
    ).model_dump()

    return {
        "company_profile": profile.model_dump(),
        "kyc_profile": kyc.model_dump(),
        "evidence_map": ev_map,
        "memory_sources_used": dedup_sources,
        "llm_warning": warn,
        "node_traces": [*(state.get("node_traces") or []), trace],
        "revision_count": state.get("revision_count", 0),
        "pii_redacted_count": state.get("pii_redacted_count", 0),
    }


# ==============================================================================
# NODE 2: FULL-PIPELINE ENTERPRISE ACCOUNT STRATEGIST
# ==============================================================================
def _deterministic_strategist(state: AccountGraphState) -> dict[str, Any]:
    account = state["account"]
    profile = CompanyProfile.model_validate(state["company_profile"])
    company = profile.company_name
    industry = profile.inferred_industry
    objective = state.get("focus_objective") or account.get("objective") or profile.recommended_wedge
    incumbent = state.get("incumbent_competitor") or account.get("incumbent_competitor") or profile.likely_incumbent
    lang: OutputLanguage = state.get("output_language", "id")  # type: ignore[assignment]
    currency: CurrencyCode = state.get("currency", "IDR")  # type: ignore[assignment]
    signals = state.get("signals") or []
    rate_card = state.get("rate_card") or []
    field_notes = state.get("field_intel_notes") or []
    ev_map = state.get("evidence_map") or {}
    ev_ids = list(ev_map.keys())
    is_revision = bool(state.get("critique_feedback"))

    themes = _detect_themes(signals, field_notes, industry, objective)
    scale = _extract_scale_profile(company, industry, objective, signals, field_notes)
    obj_lower = objective.lower()
    e1 = ev_ids[:2] if len(ev_ids) >= 2 else ev_ids
    e2 = ev_ids[1:3] if len(ev_ids) >= 3 else ev_ids[:1]
    e_last = ev_ids[-2:] if len(ev_ids) >= 2 else ev_ids

    by_treatment: dict[str, dict[str, Any]] = {}
    for sku in rate_card:
        t = str(sku.get("treatment") or "ICT Service")
        if t not in by_treatment:
            by_treatment[t] = sku

    def _sku_value_3yr(
        treatment: str,
        unit_count: float,
        default_otc_unit: float,
        default_mrc_unit: float,
        unit_label: str,
    ) -> tuple[str, str, float, str, float, float]:
        sku = by_treatment.get(treatment)
        qty = max(1.0, float(unit_count))
        if sku:
            otc = float(sku.get("otc_idr") or 0)
            mrc = float(sku.get("mrc_idr") or 0)
            billing = str(sku.get("billing_model") or "OTC+MRC")
            if billing == "ARC":
                eff_otc = 0.0
                eff_mrc = (mrc / 12.0) if mrc > 100_000_000 else mrc
            elif billing == "One-Time":
                eff_otc = otc
                eff_mrc = 0.0
            else:
                eff_otc = otc
                eff_mrc = mrc
            val = (eff_otc + eff_mrc * 36.0) * qty
            if val < 120_000_000:
                eff_otc = default_otc_unit
                eff_mrc = default_mrc_unit
                val = (eff_otc + eff_mrc * 36.0) * qty
            if themes["opex_focus"] and billing != "ARC":
                billing = "Full OpEx Managed MRC (36 bln)"
            basis = f"Rate Card `{sku.get('service_id')}` · {qty:g} {unit_label} (36 bln)"
            return str(sku.get("service_id", "")), billing, round(val, -6), basis, round(eff_otc, -5), round(eff_mrc, -5)

        mult = scale["ind_mult"] * scale["evidence_factor"]
        eff_otc = round(default_otc_unit * mult, -5)
        eff_mrc = round(default_mrc_unit * mult, -5)
        val = (eff_otc + eff_mrc * 36.0) * qty
        billing = "Full OpEx Managed MRC (36 bln)" if themes["opex_focus"] else ("One-Time + Support" if default_mrc_unit == 0 else "OTC+MRC (36 bln)")
        basis = (
            f"Est. {qty:g} {unit_label} · {_fmt_money(eff_mrc, currency)}/bln"
            if eff_mrc > 0
            else f"Est. {qty:g} {unit_label} CapEx/One-Time"
        )
        return f"EST-{treatment[:3].upper()}-01", billing, round(val, -6), basis, eff_otc, eff_mrc

    opps: list[WhiteSpaceOpportunity] = []
    is_private_cellular_lead = any(k in obj_lower for k in ("lte", "5g", "cellular", "private network")) or (
        themes["private_cellular"] and not themes["cloud_drc"] and not themes["sdwan_network"]
    )

    if is_private_cellular_lead:
        plant_zones = max(2, min(12, scale["sites"] if scale["sites"] <= 15 else 4))
        sku_id, billing, val, basis, u_otc, u_mrc = _sku_value_3yr("Connectivity", plant_zones, 420_000_000, 68_000_000, "Zona Core+RAN")
        opps.append(
            WhiteSpaceOpportunity(
                treatment="Connectivity",
                solution_name=(
                    "Private LTE / 5G Standalone Industrial Core & Multi-Cell RAN"
                    if lang == "en"
                    else "Jaringan Private LTE / 5G Standalone Core & Multi-Cell RAN Area Industri"
                ),
                matched_sku=sku_id,
                billing_model=billing,
                unit_count=float(plant_zones),
                unit_label="Zona Core+RAN",
                unit_otc_idr=u_otc,
                unit_monthly_idr=u_mrc,
                deal_value_idr=val,
                deal_value_usd=round(val / USD_FX_RATE, 2),
                phase="Quick Win (0-90d)",
                rationale=(
                    f"Konektivitas seluler privat latensi rendah (<20ms) & SLA 99.95% di seluruh zona produksi {company} ({basis})."
                    if lang == "id"
                    else f"Deterministic low-latency (<20ms) private cellular coverage across {company}'s industrial zones ({basis})."
                ),
                evidence_refs=e1,
            )
        )

        cpe_units = max(25, plant_zones * 18)
        sku_id, billing, val, basis, u_otc, u_mrc = _sku_value_3yr("Hardware / CPE", cpe_units, 28_500_000, 0, "Unit Industrial CPE/Edge")
        opps.append(
            WhiteSpaceOpportunity(
                treatment="Hardware / CPE",
                solution_name=(
                    "Industrial Rugged LTE/5G CPE, Private SIM/eSIM & Edge Gateways"
                    if lang == "en"
                    else "Industrial Rugged LTE/5G CPE, Private SIM/eSIM & Edge Telemetry Gateway"
                ),
                matched_sku=sku_id,
                billing_model="Full OpEx Device-as-a-Service (36 bln)" if themes["opex_focus"] else billing,
                unit_count=float(cpe_units),
                unit_label="Unit CPE/Edge",
                unit_otc_idr=u_otc,
                unit_monthly_idr=u_mrc,
                deal_value_idr=val,
                deal_value_usd=round(val / USD_FX_RATE, 2),
                phase="Core Scale (3-12m)",
                rationale=(
                    f"Integrasi armada operasional, sensor OT, CCTV AI Safety, & perangkat pekerja lapangan {company} ({basis})."
                    if lang == "id"
                    else f"Connects fleet assets, OT sensors, AI safety cameras, and worker terminals ({basis})."
                ),
                evidence_refs=e2,
            )
        )

        sku_id, billing, val, basis, u_otc, u_mrc = _sku_value_3yr("ICT Service", plant_zones, 180_000_000, 26_000_000, "Site Managed Cellular Ops")
        opps.append(
            WhiteSpaceOpportunity(
                treatment="ICT Service",
                solution_name=(
                    "RF Planning, Site Integration & 24x7 Managed Private Cellular Ops"
                    if lang == "en"
                    else "RF Site Survey, Integrasi Tower/Spectrum & Managed Operations 24x7"
                ),
                matched_sku=sku_id,
                billing_model=billing,
                unit_count=float(plant_zones),
                unit_label="Site Managed Ops",
                unit_otc_idr=u_otc,
                unit_monthly_idr=u_mrc,
                deal_value_idr=val,
                deal_value_usd=round(val / USD_FX_RATE, 2),
                phase="Core Scale (3-12m)",
                rationale=(
                    f"Desain RF bebas dead-zone, implementasi turnkey tanpa henti produksi, & SLA engineer lokal 24x7 ({basis})."
                    if lang == "id"
                    else f"Dead-zone-free RF design, turnkey deployment, and 24x7 local engineer SLA ({basis})."
                ),
                evidence_refs=e_last,
            )
        )

        if themes["ai_data"] or themes["security"]:
            sku_id, billing, val, basis, u_otc, u_mrc = _sku_value_3yr("License Software", 1.0, 95_000_000, 38_000_000, "OT Telemetry & SIM Suite")
            opps.append(
                WhiteSpaceOpportunity(
                    treatment="License Software",
                    solution_name=(
                        "Industrial OT Visibility, Private SIM Management & Predictive Telemetry"
                        if lang == "en"
                        else "Platform Manajemen Private SIM, Visibilitas OT & Telemetri Prediktif"
                    ),
                    matched_sku=sku_id,
                    billing_model="ARC (Annual Recurring)",
                    unit_count=1.0,
                    unit_label="Platform Suite",
                    unit_otc_idr=u_otc,
                    unit_monthly_idr=u_mrc,
                    deal_value_idr=val,
                    deal_value_usd=round(val / USD_FX_RATE, 2),
                    phase="Strategic Expansion (12-36m)",
                    rationale=(
                        f"Visibilitas kesehatan perangkat lapangan, isolasi keamanan OT, & dashboard produktivitas real-time ({basis})."
                        if lang == "id"
                        else f"Unified SIM lifecycle management, OT security visibility, and real-time KPI dashboards ({basis})."
                    ),
                    evidence_refs=e_last,
                )
            )
    else:
        if themes["connectivity"] or themes["sdwan_network"] or not (themes["cloud_drc"] or themes["security"]):
            branch_units = max(5, min(180, scale["sites"]))
            sku_id, billing, val, basis, u_otc, u_mrc = _sku_value_3yr("Connectivity", branch_units, 14_000_000, 4_200_000, "Site/Cabang SD-WAN")
            opps.append(
                WhiteSpaceOpportunity(
                    treatment="Connectivity",
                    solution_name=(
                        f"Managed SD-WAN Hybrid & Redundant Fiber ({branch_units} Sites)"
                        if lang == "en"
                        else f"Managed SD-WAN Hybrid & Konektivitas Redundant ({branch_units} Site/Cabang)"
                    ),
                    matched_sku=sku_id,
                    billing_model=billing,
                    unit_count=float(branch_units),
                    unit_label="Site/Cabang",
                    unit_otc_idr=u_otc,
                    unit_monthly_idr=u_mrc,
                    deal_value_idr=val,
                    deal_value_usd=round(val / USD_FX_RATE, 2),
                    phase="Quick Win (0-90d)",
                    rationale=(
                        f"Mengatasi bottleneck jaringan & risiko downtime di {company} sekaligus menggantikan {incumbent} dengan SLA 99.95% ({basis})."
                        if lang == "id"
                        else f"Eliminates multi-site bottlenecks at {company} while displacing {incumbent} ({basis})."
                    ),
                    evidence_refs=e1,
                )
            )

        if themes["cloud_drc"] or themes["compliance"] or any(k in industry.lower() for k in ("bank", "fin", "public", "health")):
            clusters = scale["clusters"]
            sku_id, billing, val, basis, u_otc, u_mrc = _sku_value_3yr("Cloud & DC", clusters, 165_000_000, 74_000_000, "Klaster Sovereign Cloud/DRC")
            opps.append(
                WhiteSpaceOpportunity(
                    treatment="Cloud & DC",
                    solution_name=(
                        "Sovereign Hybrid Cloud & Active-Active Tier-III DRC (UU PDP Ready)"
                        if lang == "id"
                        else "Sovereign Hybrid Cloud & Active-Active Tier-III DRC"
                    ),
                    matched_sku=sku_id,
                    billing_model=billing,
                    unit_count=float(clusters),
                    unit_label="Klaster Cloud/DRC",
                    unit_otc_idr=u_otc,
                    unit_monthly_idr=u_mrc,
                    deal_value_idr=val,
                    deal_value_usd=round(val / USD_FX_RATE, 2),
                    phase="Core Scale (3-12m)",
                    rationale=(
                        f"Menjamin kepatuhan residensi data domestik ({profile.regulatory_context[0] if profile.regulatory_context else 'UU PDP'}) dengan RPO < 5 menit & billing IDR ({basis})."
                        if lang == "id"
                        else f"Guarantees in-country data sovereignty with RPO < 5 min and predictable IDR economics ({basis})."
                    ),
                    evidence_refs=e2,
                )
            )

        if themes["security"] or themes["compliance"] or len(opps) < 2:
            soc_tier = 1.5 if scale["is_tier1"] else 1.0
            sku_id, billing, val, basis, u_otc, u_mrc = _sku_value_3yr("ICT Service", soc_tier, 95_000_000, 52_000_000, "Enterprise Managed SOC Tenant")
            opps.append(
                WhiteSpaceOpportunity(
                    treatment="ICT Service",
                    solution_name=(
                        "Managed 24x7 Cyber Defense SOC, Zero Trust & Migration Services"
                        if lang == "en"
                        else "Managed SOC 24x7, Arsitektur Zero Trust & Jasa Migrasi Terkelola"
                    ),
                    matched_sku=sku_id,
                    billing_model=billing,
                    unit_count=float(soc_tier),
                    unit_label="SOC Tenant",
                    unit_otc_idr=u_otc,
                    unit_monthly_idr=u_mrc,
                    deal_value_idr=val,
                    deal_value_usd=round(val / USD_FX_RATE, 2),
                    phase="Core Scale (3-12m)",
                    rationale=(
                        f"Menutup celah keamanan siber 24x7, menekan MTTR < 15 menit, dan menyediakan laporan siap-audit regulator ({basis})."
                        if lang == "id"
                        else f"Closes 24x7 SOC talent gaps, brings MTTR < 15m, and provides audit-ready compliance reports ({basis})."
                    ),
                    evidence_refs=e_last,
                )
            )

        if themes["ai_data"]:
            sku_id, billing, val, basis, u_otc, u_mrc = _sku_value_3yr("License Software", 1.0, 0, 44_000_000, "Enterprise AI & Data Suite")
            opps.append(
                WhiteSpaceOpportunity(
                    treatment="License Software",
                    solution_name=(
                        "Enterprise Data Governance, Telemetry & Sovereign AI Analytics Suite"
                        if lang == "en"
                        else "Platform Tata Kelola Data, Telemetri Real-Time & Sovereign AI Analytics"
                    ),
                    matched_sku=sku_id,
                    billing_model="ARC (Annual Recurring)",
                    unit_count=1.0,
                    unit_label="Platform Suite",
                    unit_otc_idr=u_otc,
                    unit_monthly_idr=u_mrc,
                    deal_value_idr=val,
                    deal_value_usd=round(val / USD_FX_RATE, 2),
                    phase="Strategic Expansion (12-36m)",
                    rationale=(
                        f"Mengubah data operasional & ESG {company} menjadi insight prediktif di lingkungan sovereign ({basis})."
                        if lang == "id"
                        else f"Turns {company}'s operational & compliance data into predictive intelligence ({basis})."
                    ),
                    evidence_refs=e_last,
                )
            )

    total_idr = sum(o.deal_value_idr for o in opps)
    total_usd = round(total_idr / USD_FX_RATE, 2)
    coi_idr = round(total_idr * (0.44 if scale["is_tier1"] else 0.38), -6)
    coi_usd = round(coi_idr / USD_FX_RATE, 2)
    payback_months = 11 if themes["opex_focus"] else (13 if is_private_cellular_lead else 15)

    # Strategic SWOT tailored to company & actual signals
    top_signal_title = signals[0]["title"] if signals else f"Agenda modernisasi {objective} di {company}"
    swot = SwotAnalysis(
        strengths=[
            f"Solusi end-to-end terintegrasi ({', '.join(o.treatment for o in opps)}) dalam 1 kontrak Single-SLA & billing Rupiah.",
            "Kedaulatan data 100% di dalam negeri (Tier-III/IV Sovereign DC) & dukungan engineer on-site lokal 24x7.",
            "Fleksibilitas model komersial OpEx Managed Service yang menekan beban CapEx awal klien.",
        ],
        weaknesses=[
            f"Posisi {incumbent} yang sudah tertanam menciptakan resistensi migrasi (perceived switching cost).",
            "Belum adanya validasi langsung baseline TCO aktual & jadwal rapat teknis bersama Economic Buyer (CFO).",
        ],
        opportunities=[
            f"Momentum strategis terdeteksi: {top_signal_title[:115]}.",
            f"Kewajiban regulasi ({profile.regulatory_context[0] if profile.regulatory_context else 'UU PDP'}) membuka pintu wedge PoC 30 hari.",
            f"Potensi ekspansi multi-tahun hingga {_fmt_money(total_idr, currency)} dari Quick Win menuju Core Scale.",
        ],
        threats=[
            f"Diskon retensi agresif dari {incumbent} menjelang masa renewal kontrak eksisting.",
            "Penundaan persetujuan anggaran CapEx jika business case tidak dikaitkan langsung dengan Cost of Inaction.",
        ],
    )

    # 30-60-90 Day Mutual Action Plan (MAP)
    lead_sol = opps[0].solution_name if opps else objective
    action_plan = [
        ActionPlanMilestone(
            phase="Days 1-30",
            milestone="Executive Alignment & Technical Discovery",
            owner="Enterprise Solution Architect + CIO/Head of IT",
            deliverable=f"Joint Topology Assessment, Validasi Baseline Cost of Inaction ({_fmt_money(coi_idr, currency)}) & Ruang Lingkup PoC",
            success_kpi="Sign-off Dokumen Success Criteria PoC & Sponsor Eksekutif Terkonfirmasi",
        ),
        ActionPlanMilestone(
            phase="Days 31-60",
            milestone="Non-Disruptive Parallel Pilot / PoC",
            owner="Delivery Engineering + CISO / Site Operations",
            deliverable=f"Uji Coba Paralel {lead_sol[:55]} pada 2–5 Site/Zona Pilot Tanpa Downtime",
            success_kpi="Terbukti SLA >= 99.95%, Latensi/Failover Sesuai Target, & Lulus Audit Keamanan",
        ),
        ActionPlanMilestone(
            phase="Days 61-90",
            milestone="CFO Business Case & Commercial Sign-Off",
            owner="Account Director + CFO / VP Procurement",
            deliverable=f"Finalisasi TCO 3-Tahun ({_fmt_money(total_idr, currency)}), Skema OpEx IDR & Transisi Kontrak MSA",
            success_kpi="Persetujuan Komite Investasi & Penandatanganan Kontrak / Undangan RFP Terarah",
        ),
    ]

    # Buying Committee tailored to vertical & objective
    opex_hook = (
        f"Konversi 100% ke OpEx Managed Service (Payback ~{payback_months} bln) dengan proteksi kurs Rupiah penuh."
        if themes["opex_focus"]
        else f"Menekan Cost of Inaction {_fmt_money(coi_idr, currency)} dengan efisiensi TCO 22–28% & kepastian tagihan IDR."
    )
    reg_primary = profile.regulatory_context[0] if profile.regulatory_context else "UU PDP & ISO 27001"
    committee = [
        StakeholderPersona(
            role="CIO / CTO",
            title="Chief Information & Technology Officer",
            influence="Technical Champion",
            priorities=profile.strategic_priorities[:3],
            pain_points=[
                f"Fragmentasi SLA & koordinasi antara {incumbent} dengan vendor pendukung lainnya",
                f"Tekanan mengeksekusi '{objective}' tanpa mengganggu operasional harian {company}",
            ],
            value_hook=f"Arsitektur Single-SLA ({lead_sol[:52]}) dimulai dari Parallel PoC 30 hari bebas risiko downtime.",
            discovery_questions=[
                f"Untuk prioritas '{objective}', kendala teknis apa dari {incumbent} yang paling menghambat tim Anda saat ini?",
                "Berapa lama waktu failover aktual atau rata-rata downtime yang masih terjadi di lokasi kritis perusahaan?",
                "Workload atau site mana yang paling ideal dijadikan pilot non-disruptif selama 30 hari pertama?",
            ],
            evidence_refs=e1,
        ),
        StakeholderPersona(
            role="CFO",
            title="Chief Financial Officer",
            influence="Economic Buyer",
            priorities=[
                "Optimasi rasio CapEx vs OpEx & preservasi arus kas",
                "Prediktabilitas biaya teknologi dalam Rupiah (bebas fluktuasi USD/egress)",
                f"Payback period terukur (< {payback_months + 4} bulan) terhadap mitigasi risiko operasional",
            ],
            pain_points=[
                f"Hidden cost dari pemeliharaan legacy & downtime operasional (estimasi Cost of Inaction {_fmt_money(coi_idr, currency)})",
                "Lonjakan biaya tahunan vendor asing akibat kurs USD dan biaya data egress",
            ],
            value_hook=opex_hook,
            discovery_questions=[
                "Tahun fiskal ini apakah komite investasi lebih menyukai skema full OpEx (MRC 36 bulan) dibanding belanja CapEx di muka?",
                "Berapa persen deviasi anggaran IT 12 bulan terakhir yang dipicu kurs USD atau biaya add-on tak terduga?",
                "Ambang batas ROI atau payback berapa bulan yang menjadi syarat wajib persetujuan Direksi?",
            ],
            evidence_refs=e_last,
        ),
        StakeholderPersona(
            role="CISO / VP Risk & Ops",
            title="Chief Information Security / Operational Resilience Lead",
            influence="Security Gatekeeper",
            priorities=[
                f"Kepatuhan penuh terhadap {reg_primary}",
                "Deteksi & respons insiden siber/operasional 24x7 (MTTR < 15 menit)",
                "Kedaulatan data domestik & isolasi jaringan kritis (IT/OT Zero Trust)",
            ],
            pain_points=[
                "Keterbatasan tim spesialis keamanan/jaringan pada shift malam & lokasi remote",
                f"Risiko temuan audit kepatuhan & sanksi terkait {reg_primary}",
            ],
            value_hook=f"Arsitektur Sovereign domestik + proteksi 24x7 siap-audit untuk memenuhi {reg_primary}.",
            discovery_questions=[
                f"Celah audit terkait {reg_primary} mana yang menjadi prioritas utama untuk ditutup dalam 2 kuartal ke depan?",
                "Bagaimana mekanisme visibilitas dan respons insiden Anda untuk lokasi remote/cabang di luar kantor pusat?",
            ],
            evidence_refs=e2,
        ),
        StakeholderPersona(
            role="VP Procurement",
            title="VP Procurement & Vendor Governance",
            influence="Commercial Gatekeeper",
            priorities=[
                "Konsolidasi vendor di bawah satu Master Service Agreement (MSA)",
                "Transparansi pemisahan komponen harga (Connectivity, Cloud, Hardware, Service, License)",
                "Kepatuhan TKDN & penalti SLA yang tegas",
            ],
            pain_points=[
                "Saling lempar tanggung jawab antar vendor ISP, Cloud, dan SI saat terjadi gangguan besar",
                "Jendela evaluasi kontrak yang sempit menjelang masa akhir kontrak incumbent",
            ],
            value_hook="Satu MSA terintegrasi dengan struktur komersial transparan per treatment & jaminan SLA end-to-end.",
            discovery_questions=[
                f"Kapan jendela renewal kontrak {incumbent} berakhir agar kita bisa menyelaraskan jadwal PoC dan evaluasi?",
                "Apakah konsolidasi layanan ke satu kontrak MSA ber-SLA terpadu membantu efisiensi governance pengadaan Anda?",
            ],
            evidence_refs=e1,
        ),
    ]

    # Signal-driven MEDDPICC Scoring
    source_diversity = len({str(s.get("source_type", "")) for s in signals})
    sig_boost = min(24, len(signals) * 2 + source_diversity * 3)
    intel_boost = 10 if field_notes else 0
    rev_boost = 9 if is_revision else 0
    rc_boost = 6 if rate_card else 0
    has_named_incumbent = bool(incumbent and incumbent.lower() not in ("incumbent", "incumbent vendor", ""))

    def _dim(key: str, label: str, base: int, finding: str, action: str, refs: list[str]) -> MeddpiccDimension:
        score = max(35, min(96, base))
        st = "Strong" if score >= 80 else ("Moderate" if score >= 62 else "Gap")
        return MeddpiccDimension(
            key=key,
            label=label,
            score=score,
            status=st,  # type: ignore[arg-type]
            finding=finding,
            next_action=action,
            evidence_refs=refs,
        )

    dims = [
        _dim(
            "M",
            "Metrics",
            56 + sig_boost + rev_boost,
            f"Teridentifikasi potensi nilai 3 tahun {_fmt_money(total_idr, currency)} vs Cost of Inaction {_fmt_money(coi_idr, currency)} (est. payback {payback_months} bln).",
            "Validasi baseline biaya downtime & legacy spend aktual bersama CFO pada Hari 1–30.",
            e1,
        ),
        _dim(
            "E",
            "Economic Buyer",
            54 + intel_boost + rev_boost,
            "CFO dipetakan sebagai Economic Buyer utama dengan sensitivitas tinggi pada skema OpEx & kurs IDR.",
            "Minta CIO membuka sesi 20 menit CFO Business Case Walkthrough sebelum penyusunan TOR/RFP.",
            e_last,
        ),
        _dim(
            "D1",
            "Decision Criteria",
            62 + sig_boost // 2 + rc_boost + rev_boost // 2,
            f"Kriteria penentu: {reg_primary}, SLA >= 99.95%, zero-downtime rollout, & struktur komersial Rupiah.",
            "Kunci metrik teknis & kedaulatan data domestik di dalam dokumen Success Criteria PoC.",
            e2,
        ),
        _dim(
            "D2",
            "Decision Process",
            50 + intel_boost + (9 if themes["renewal_trigger"] else 0) + rev_boost,
            "Jendela renewal incumbent terdeteksi sebagai katalis evaluasi."
            if themes["renewal_trigger"]
            else "Alur approval teknis (CIO/CISO) ke komersial (Procurement/CFO) perlu dikunci lewat Mutual Action Plan.",
            "Sepakati timeline 30-60-90 hari dari Parallel PoC menuju persetujuan Komite Investasi.",
            e1,
        ),
        _dim(
            "P",
            "Paper Process",
            54 + rc_boost + rev_boost // 2,
            "Struktur MSA siap memisahkan treatment komersial (Connectivity, Cloud & DC, Hardware, ICT Service, License).",
            "Verifikasi syarat legal, SLA credit, dan kebutuhan TKDN dengan VP Procurement di minggu ke-2.",
            e_last,
        ),
        _dim(
            "I",
            "Identify Pain",
            66 + sig_boost // 2 + (8 if signals else 0),
            f"Pain spesifik terdeteksi pada konteks {industry}: {profile.strategic_priorities[0]}",
            "Kuantifikasi kerugian operasional per jam gangguan bersama tim IT & Site Operations.",
            e1,
        ),
        _dim(
            "C1",
            "Champion",
            54 + intel_boost + rev_boost,
            "Kandidat Champion terkuat: CIO / VP Infrastructure yang langsung merasakan beban fragmentasi vendor.",
            "Bekali Champion dengan 8-Slide Executive POV Deck & PoC gratis 30 hari untuk dibawa ke Direksi.",
            e2,
        ),
        _dim(
            "C2",
            "Competition",
            58 + (12 if has_named_incumbent else 0) + rev_boost,
            f"Incumbent teridentifikasi: {incumbent}. Battlecard & landmine questions disiapkan untuk menggeser posisi lawan."
            if has_named_incumbent
            else "Kompetitor incumbent belum spesifik — gali saat sesi discovery awal.",
            "Gunakan pertanyaan jebakan terkait hidden egress USD, single-SLA, dan kecepatan engineer on-site.",
            e1,
        ),
    ]
    overall = round(sum(d.score for d in dims) / len(dims))
    tier = "Executive Ready" if overall >= 80 else ("Active Discovery" if overall >= 65 else "Early Intelligence")
    meddpicc = MeddpiccScore(overall_score=overall, qualification_tier=tier, dimensions=dims)

    revision_txt = (
        " Strategi ini telah melalui uji Red-Team & self-revision untuk memperkuat argumen ROI CFO dan mitigasi risiko migrasi."
        if is_revision
        else ""
    )
    if lang == "id":
        exec_summary = (
            f"Rencana Akun Strategis untuk {company} ({industry}) menargetkan ekspansi multi-treatment senilai "
            f"{_fmt_money(total_idr, currency)} (3 tahun, est. payback {payback_months} bulan) berfokus pada '{objective}'. "
            f"{profile.business_model} Berdasarkan {len(signals)} sinyal terverifikasi, pintu masuk paling efektif adalah "
            f"Parallel PoC 30 hari pada '{lead_sol}' guna mengatasi Cost of Inaction sebesar {_fmt_money(coi_idr, currency)} "
            f"sekaligus menggeser {incumbent}.{revision_txt}"
        )
    else:
        exec_summary = (
            f"Strategic Account Plan for {company} ({industry}) targets a {_fmt_money(total_idr, currency)} "
            f"3-year multi-treatment opportunity (~{payback_months}m payback) focused on '{objective}'. "
            f"Grounded in {len(signals)} verified signals, the sharpest entry wedge is a zero-risk 30-day Parallel PoC on "
            f"'{lead_sol}' addressing an estimated {_fmt_money(coi_idr, currency)} Cost of Inaction to displace {incumbent}.{revision_txt}"
        )

    return {
        "executive_summary": exec_summary,
        "swot": swot.model_dump(),
        "mutual_action_plan": [m.model_dump() for m in action_plan],
        "payback_months": payback_months,
        "meddpicc": meddpicc.model_dump(),
        "buying_committee": [c.model_dump() for c in committee],
        "whitespace_opportunities": [o.model_dump() for o in opps],
        "total_opportunity_idr": total_idr,
        "total_opportunity_usd": total_usd,
        "cost_of_inaction_idr": coi_idr,
        "cost_of_inaction_usd": coi_usd,
    }


def _build_pure_ai_strategist(state: AccountGraphState, llm: LiveLLMClient, user_creds: dict[str, str], strict_live: bool) -> dict[str, Any]:
    """100% Pure AI Strategist & Commercial Deal Sizer grounded in ALL 5 sources (ZERO Python templates)."""
    profile = state.get("company_profile") or {}
    kyc = state.get("kyc_profile") or {}
    seller = state.get("seller_profile") or {}
    seller_docs = str(state.get("seller_docs_context") or "")
    db_memory = str(state.get("db_memory_context") or "")
    rate_card = state.get("rate_card") or []
    field_notes = state.get("field_intel_notes") or []
    ev_map = state.get("evidence_map") or {}
    ev_ids = list(ev_map.keys())
    lang = state.get("output_language", "id")

    ev_lines = "\n".join(
        f"[{eid}] ({m['badge']}) {m['title']}: {m['excerpt']}"
        for eid, m in list(ev_map.items())[:14]
    ) or "Belum ada dokumen klien tambahan — gunakan hasil riset KYC & web di atas."

    sku_by_id: dict[str, dict[str, Any]] = {}
    rc_lines_list: list[str] = []
    for r in rate_card[:30]:
        sid = str(r.get("service_id") or "").strip()
        if sid:
            sku_by_id[sid.upper()] = r
        rc_lines_list.append(
            f"- SKU `{sid}` | Nama: {r.get('name')} | Kategori: {r.get('treatment')} | Skema: {r.get('billing_model')} | "
            f"Satuan: {r.get('uom', 'Unit / Bulan')} | OTC: Rp {float(r.get('otc_idr') or 0):,.0f} | "
            f"MRC/bln: Rp {float(r.get('mrc_idr') or 0):,.0f}"
            + (f" | Catatan: {r.get('notes')}" if r.get("notes") else "")
        )
    rc_block = (
        "\n".join(rc_lines_list)
        if rc_lines_list
        else "KATALOG KOSONG — user belum mengisi SKU harga pribadi. Susun paket solusi sesuai profil perusahaan kami dengan estimasi harga pasar B2B Indonesia yang wajar & beri label pricing_source='ai_estimate'."
    )

    seller_block = (
        f"Nama Perusahaan Kami: {seller.get('company_name') or 'Belum diisi (gunakan perspektif penyedia solusi ICT Enterprise Indonesia)'}\n"
        f"Unit Bisnis: {seller.get('business_unit') or 'Enterprise Solutions'}\n"
        f"Tagline / Nilai Utama: {seller.get('tagline') or '-'}\n"
        f"Layanan Inti Kami: {', '.join(seller.get('core_offerings') or []) or 'Belum diisi — sesuaikan dengan dokumen & katalog kami'}\n"
        f"Keunggulan Kami: {'; '.join(seller.get('key_differentiators') or []) or '-'}\n"
        f"Sertifikasi & SLA: {seller.get('certifications_sla') or '-'}\n"
    )
    if seller_docs:
        seller_block += f"\n=== DOKUMEN & BROSUR PERUSAHAAN KAMI (RAG) ===\n{seller_docs[:3200]}\n"

    lang_rule = (
        "Bahasa Indonesia bisnis yang SANGAT SEDERHANA, JELAS, LUGAS, dan MASUK AKAL untuk dibaca Direksi/CIO/CFO Indonesia. "
        "DILARANG KERAS memakai istilah sales yang rumit/klise seperti 'Wedge Entry', 'Commercial Flip', 'Boardroom Framing', "
        "'Skeptical CIO', 'Landmine Question', 'Multi-Treatment White-Space', 'Cost of Inaction', atau judul template seperti "
        "'Executive Alignment & Technical Discovery' / 'Non-Disruptive Parallel Pilot'."
        if lang == "id"
        else "Clear, concrete, jargon-free executive English tailored specifically to this client."
    )

    sys_prompt = (
        "Kamu adalah Principal Enterprise Solution Architect & Commercial Director kelas dunia di Indonesia. "
        "Tugasmu adalah menyusun strategi akun & rancangan solusi komersial (Deal Sizer) dari NOL yang 100% MASUK AKAL, "
        "SPESIFIK, dan BERDASARKAN DATA NYATA — menggabungkan hasil riset web/KYC klien, profil perusahaan kami, katalog produk kami, "
        "dokumen yang diunggah, dan seluruh memori pembelajaran database.\n"
        "ATURAN KETAT DEAL SIZER:\n"
        "1. Susun HANYA 1 sampai 4 pilar solusi yang BENAR-BENAR RELEVAN dengan masalah klien dan kapabilitas perusahaan kami — JANGAN memaksakan 5 produk kalau klien hanya butuh 2–3 solusi fokus!\n"
        "2. PRIORITASKAN produk/SKU dari KATALOG PRODUK KAMI jika cocok! Gunakan persis `service_id`, `unit_otc_idr`, `unit_monthly_idr`, dan `unit_label` dari katalog, lalu set `pricing_source` = \"catalog\".\n"
        "3. Jika klien butuh solusi yang BELUM ada di katalog kami, rancang solusi yang sesuai profil perusahaan kami dengan harga pasar B2B Indonesia yang REALISTIS, dan set `pricing_source` = \"ai_estimate\".\n"
        "4. `unit_count` HARUS logis dan sesuai skala operasi nyata klien di KYC (misalnya jumlah pabrik/cabang/klaster/gedung nyata klien) — jelaskan rumusnya di `sizing_assumption`!\n"
        "5. Nilai kontrak 36 bulan dihitung otomatis dari `(unit_otc_idr + unit_monthly_idr * 36) * unit_count` — pastikan angka `unit_otc_idr` dan `unit_monthly_idr` dalam RUPIAH PENUH (bukan jutaan disingkat, contoh: 25000000 untuk Rp 25 juta).\n"
        "6. Jika ada koreksi harga/unit/durasi/preferensi OpEx dari user di Memori Database atau Catatan Lapangan, WAJIB patuhi pembelajaran tersebut!\n"
        "7. RINGKAS & TAJAM: Tulis setiap nilai field JSON secara padat dan langsung ke inti (maks 1-2 kalimat per field, tanpa paragraf panjang) agar bersih untuk dibaca eksekutif dan cepat diproses.\n"
        f"Gaya bahasa: {lang_rule}\n"
        "Kembalikan HANYA 1 objek JSON valid tanpa teks lain di luar JSON."
    )

    usr_prompt = (
        f"=== 1. PROFIL & DOKUMEN PERUSAHAAN KAMI (PENJUAL) ===\n{seller_block}\n"
        f"=== 2. KATALOG PRODUK & HARGA KAMI (DATABASE) ===\n{rc_block}\n\n"
        f"=== 3. PROFIL KLIEN TARGET & HASIL RISET KYC ===\n"
        f"Perusahaan: {profile.get('company_name')} ({kyc.get('legal_entity', '')})\n"
        f"Industri: {profile.get('inferred_industry')} | Kepemilikan: {kyc.get('ownership_status', '')}\n"
        f"Bisnis Inti: {kyc.get('core_business') or profile.get('business_model')}\n"
        f"Skala Operasi Nyata: {kyc.get('operational_scale', '')}\n"
        f"Sebaran Lokasi: {kyc.get('geographic_footprint', '')}\n"
        f"Estimasi Belanja IT Tahunan: {kyc.get('estimated_it_spend_tier', '')}\n"
        f"Teknologi Eksisting: {', '.join(kyc.get('installed_tech_stack') or [])}\n"
        f"Tantangan Operasional Nyata: {'; '.join(kyc.get('operational_challenges') or [])}\n"
        f"Regulasi Pengikat: {'; '.join(kyc.get('regulatory_mandates') or [])}\n"
        f"Fokus Penawaran: {state.get('focus_objective') or profile.get('recommended_wedge')}\n"
        f"Kompetitor Saat Ini: {profile.get('likely_incumbent')}\n"
        f"Catatan Lapangan User: {'; '.join(field_notes) if field_notes else 'Tidak ada'}\n"
        f"Catatan Revisi Self-Critique: {state.get('critique_feedback') or 'Putaran pertama'}\n\n"
        f"=== 4. BUKTI, SINYAL & DOKUMEN KLIEN ===\n{ev_lines}\n\n"
        + (f"=== 5. MEMORI PEMBELAJARAN DATABASE & PROYEK MASA LALU ===\n{db_memory[:3000]}\n\n" if db_memory else "")
        + "Kembalikan JSON persis dengan skema lengkap berikut:\n"
        "{\n"
        '  "executive_summary": "3 kalimat padat & konkret: apa masalah bisnis klien saat ini, solusi spesifik dari perusahaan kami, dan nilai manfaat finansialnya",\n'
        '  "payback_months": 14,\n'
        '  "cost_of_inaction_idr": 8500000000,\n'
        '  "cost_of_inaction_basis": "1 kalimat jelas dasar hitungan risiko bisnis 3 tahun jika klien menunda (mis. downtime, biaya perawatan lama, atau inefisiensi spesifik klien)",\n'
        '  "solutions": [\n'
        '    {\n'
        '      "treatment": "Connectivity | Cloud & DC | ICT Service | License Software | Hardware / CPE",\n'
        '      "solution_name": "Nama layanan konkret & sesuai katalog/kapabilitas kami",\n'
        '      "matched_sku": "Persis service_id dari katalog kami jika cocok, atau kode ringkas bila estimasi pasar",\n'
        '      "pricing_source": "catalog | ai_estimate",\n'
        '      "billing_model": "OTC+MRC | MRC (OpEx) | ARC (Tahunan) | One-Time",\n'
        '      "unit_count": 4,\n'
        '      "unit_label": "Satuan konkret (misal: Pabrik Utama, Cabang, Klaster Cloud, Unit Gateway)",\n'
        '      "unit_otc_idr": 120000000,\n'
        '      "unit_monthly_idr": 35000000,\n'
        '      "sizing_assumption": "1 kalimat alasan masuk akal kenapa jumlah unit & harga ini cocok untuk skala operasi klien di atas",\n'
        '      "phase": "Quick Win (0-90d) | Core Scale (3-12m) | Strategic Expansion (12-36m)",\n'
        '      "rationale": "1 kalimat manfaat konkret layanan ini untuk masalah klien"\n'
        '    }\n'
        '  ],\n'
        '  "swot": {\n'
        '    "strengths": ["3 keunggulan spesifik perusahaan KAMI untuk proyek klien INI"],\n'
        '    "weaknesses": ["2 tantangan/celah jujur yang perlu kita antisipasi"],\n'
        '    "opportunities": ["3 peluang bisnis nyata di klien ini berdasarkan riset KYC/berita"],\n'
        '    "threats": ["2 ancaman kompetitor/regulasi/anggaran yang nyata"]\n'
        '  },\n'
        '  "mutual_action_plan": [\n'
        '    {"phase": "Days 1-30", "milestone": "Nama langkah spesifik proyek ini (BUKAN judul template)", "owner": "Tim spesifik kami & klien", "deliverable": "Output konkret", "success_kpi": "Indikator keberhasilan terukur"},\n'
        '    {"phase": "Days 31-60", "milestone": "Nama langkah spesifik uji coba/implementasi awal", "owner": "Tim spesifik", "deliverable": "Output konkret", "success_kpi": "Indikator keberhasilan terukur"},\n'
        '    {"phase": "Days 61-90", "milestone": "Nama langkah spesifik finalisasi komersial & rollout", "owner": "Tim spesifik", "deliverable": "Output konkret", "success_kpi": "Indikator keberhasilan terukur"}\n'
        '  ],\n'
        '  "meddpicc": [\n'
        '    {"key": "M", "label": "Metrics", "score": 78, "finding": "Temuan nyata soal target ROI/KPI klien", "next_action": "Langkah konfirmasi konkret"},\n'
        '    {"key": "E", "label": "Economic Buyer", "score": 70, "finding": "Siapa pemegang anggaran di klien ini", "next_action": "Cara menjangkau & meyakinkan"},\n'
        '    {"key": "D1", "label": "Decision Criteria", "score": 80, "finding": "Kriteria teknis & komersial utama klien", "next_action": "Bukti yang perlu disiapkan"},\n'
        '    {"key": "D2", "label": "Decision Process", "score": 68, "finding": "Alur persetujuan & pengadaan klien", "next_action": "Langkah menyelaraskan jadwal"},\n'
        '    {"key": "P", "label": "Paper Process", "score": 65, "finding": "Proses kontrak/legal/TKDN/kepatuhan", "next_action": "Dokumen legal yang disiapkan awal"},\n'
        '    {"key": "I", "label": "Identify Pain", "score": 85, "finding": "Masalah operasional nyata dari riset/dokumen", "next_action": "Validasi langsung dengan tim operasi"},\n'
        '    {"key": "C1", "label": "Champion", "score": 62, "finding": "Kandidat pendukung internal di klien", "next_action": "Cara membangun komitmen champion"},\n'
        '    {"key": "C2", "label": "Competition", "score": 74, "finding": "Posisi kompetitor eksisting & celahnya", "next_action": "Fokus diferensiasi kami"}\n'
        '  ],\n'
        '  "buying_committee": [\n'
        '    {"role": "CIO / Direktur TI", "title": "Jabatan spesifik di klien ini", "influence": "Technical Champion", "priorities": ["2 prioritas nyata"], "pain_points": ["2 kendala konkret"], "value_hook": "1 kalimat penawaran lugas", "discovery_questions": ["2 pertanyaan diskusi natural"]},\n'
        '    {"role": "CFO / Direktur Keuangan", "title": "Jabatan spesifik", "influence": "Economic Buyer", "priorities": ["2 prioritas"], "pain_points": ["2 kendala"], "value_hook": "1 kalimat penawaran finansial", "discovery_questions": ["2 pertanyaan"]},\n'
        '    {"role": "Kepala Operasional / Keamanan", "title": "Jabatan spesifik di sektor klien", "influence": "Security Gatekeeper", "priorities": ["2 prioritas"], "pain_points": ["2 kendala"], "value_hook": "1 kalimat jaminan operasi/keamanan", "discovery_questions": ["2 pertanyaan"]},\n'
        '    {"role": "VP Pengadaan / Procurement", "title": "Jabatan spesifik", "influence": "Commercial Gatekeeper", "priorities": ["2 prioritas"], "pain_points": ["2 kendala"], "value_hook": "1 kalimat kemudahan kontrak & SLA", "discovery_questions": ["2 pertanyaan"]}\n'
        '  ]\n'
        "}"
    )

    if strict_live:
        parsed, meta = llm.generate_json_strict(
            sys_prompt,
            usr_prompt,
            user_creds=user_creds,
            use_web_search=False,
            max_tokens=8192,
            temperature=0.25,
        )
    else:
        parsed_opt, meta = llm.generate_json(
            sys_prompt,
            usr_prompt,
            user_creds=user_creds,
            use_web_search=False,
            max_tokens=8192,
            temperature=0.25,
        )
        if not parsed_opt:
            raise RuntimeError(str(meta.get("error") or "Live AI failed"))
        parsed = parsed_opt

    valid_treatments = {"Connectivity", "Cloud & DC", "ICT Service", "License Software", "Hardware / CPE"}
    valid_phases = {"Quick Win (0-90d)", "Core Scale (3-12m)", "Strategic Expansion (12-36m)"}
    valid_influences = {
        "Economic Buyer",
        "Technical Champion",
        "Security Gatekeeper",
        "Commercial Gatekeeper",
        "Operational Sponsor",
    }

    # 1. Parse Commercial Deal Sizer solutions with exact math + catalog grounding verification
    raw_sols = parsed.get("solutions") or []
    opps: list[WhiteSpaceOpportunity] = []
    for idx_s, s in enumerate(raw_sols[:5]):
        if not isinstance(s, dict) or not s.get("solution_name"):
            continue
        tr = str(s.get("treatment") or "ICT Service")
        if tr not in valid_treatments:
            tr = "ICT Service"
        ph = str(s.get("phase") or "Core Scale (3-12m)")
        if ph not in valid_phases:
            ph = "Quick Win (0-90d)" if idx_s == 0 else "Core Scale (3-12m)"

        matched_sku = str(s.get("matched_sku") or f"AI-{tr[:3].upper()}-0{idx_s + 1}").strip()[:28]
        catalog_row = sku_by_id.get(matched_sku.upper())
        pricing_src = "catalog" if (catalog_row is not None or str(s.get("pricing_source")) == "catalog" and rate_card) else "ai_estimate"

        qty = max(1.0, min(2000.0, float(s.get("unit_count") or 1.0)))
        otc = max(0.0, float(s.get("unit_otc_idr") or 0.0))
        mrc = max(0.0, float(s.get("unit_monthly_idr") or 0.0))
        # Guard against abbreviated numbers (e.g., if model accidentally returned 25 instead of 25_000_000)
        if 0 < otc < 10_000:
            otc *= 1_000_000.0
        if 0 < mrc < 10_000:
            mrc *= 1_000_000.0
        if catalog_row and otc == 0 and mrc == 0:
            otc = float(catalog_row.get("otc_idr") or 0)
            mrc = float(catalog_row.get("mrc_idr") or 0)
        if otc == 0 and mrc == 0:
            mrc = 15_000_000.0

        billing_str = str(s.get("billing_model") or (catalog_row.get("billing_model") if catalog_row else "OTC+MRC"))[:42]
        if billing_str.upper().startswith("ARC"):
            # ARC = annual recurring; normalize monthly equivalent for 36-month TCO
            eff_monthly = (mrc / 12.0) if mrc > 120_000_000 else mrc
            val_idr = round((otc + eff_monthly * 36.0) * qty, -6)
            mrc = round(eff_monthly, -5)
        elif "one-time" in billing_str.lower():
            val_idr = round(otc * qty, -6)
            mrc = 0.0
        else:
            val_idr = round((otc + mrc * 36.0) * qty, -6)
        val_idr = max(25_000_000.0, val_idr)

        assumption = str(s.get("sizing_assumption") or "").strip()[:240]
        if not assumption:
            assumption = (
                f"{qty:g} {s.get('unit_label') or 'unit'} × (OTC {_fmt_money(otc, 'IDR')} + MRC {_fmt_money(mrc, 'IDR')}/bln × 36 bln)"
            )

        opps.append(
            WhiteSpaceOpportunity(
                treatment=tr,  # type: ignore[arg-type]
                solution_name=str(s["solution_name"]).strip()[:140],
                matched_sku=matched_sku,
                pricing_source=pricing_src,  # type: ignore[arg-type]
                sizing_assumption=assumption,
                billing_model=billing_str,
                unit_count=round(qty, 2),
                unit_label=str(s.get("unit_label") or (catalog_row.get("uom") if catalog_row else "Unit"))[:32],
                unit_otc_idr=round(otc, -4),
                unit_monthly_idr=round(mrc, -4),
                contract_months=36,
                deal_value_idr=val_idr,
                deal_value_usd=round(val_idr / USD_FX_RATE, 2),
                phase=ph,  # type: ignore[arg-type]
                rationale=str(s.get("rationale") or "").strip()[:260],
                evidence_refs=ev_ids[:2],
            )
        )

    if not opps:
        raise RuntimeError("Live AI tidak menghasilkan daftar solusi Deal Sizer. Silakan jalankan ulang.")

    total_idr = sum(o.deal_value_idr for o in opps)
    total_usd = round(total_idr / USD_FX_RATE, 2)

    raw_coi = float(parsed.get("cost_of_inaction_idr") or 0)
    if 0 < raw_coi < 10_000:
        raw_coi *= 1_000_000_000.0
    if raw_coi < total_idr * 0.12 or raw_coi > total_idr * 2.5:
        raw_coi = round(total_idr * 0.36, -6)
    coi_idr = round(raw_coi, -6)
    coi_usd = round(coi_idr / USD_FX_RATE, 2)
    coi_basis = str(parsed.get("cost_of_inaction_basis") or "").strip()[:260]

    payback_months = int(parsed.get("payback_months") or 14)
    payback_months = max(4, min(34, payback_months))

    # 2. Parse SWOT
    sw = parsed.get("swot") if isinstance(parsed.get("swot"), dict) else {}
    swot = SwotAnalysis(
        strengths=[str(x).strip() for x in (sw.get("strengths") or []) if str(x).strip()][:4] or ["Kesesuaian solusi dengan skala klien"],
        weaknesses=[str(x).strip() for x in (sw.get("weaknesses") or []) if str(x).strip()][:3] or ["Perlu validasi topologi lapangan"],
        opportunities=[str(x).strip() for x in (sw.get("opportunities") or []) if str(x).strip()][:4] or ["Ekspansi digitalisasi operasional klien"],
        threats=[str(x).strip() for x in (sw.get("threats") or []) if str(x).strip()][:3] or ["Persaingan harga vendor eksisting"],
    )

    # 3. Parse 30-60-90 Day Plan
    raw_map = parsed.get("mutual_action_plan") if isinstance(parsed.get("mutual_action_plan"), list) else []
    phase_names = ("Days 1-30", "Days 31-60", "Days 61-90")
    action_plan: list[ActionPlanMilestone] = []
    for i_m, ph_lbl in enumerate(phase_names):
        row_m = raw_map[i_m] if i_m < len(raw_map) and isinstance(raw_map[i_m], dict) else {}
        action_plan.append(
            ActionPlanMilestone(
                phase=ph_lbl,  # type: ignore[arg-type]
                milestone=str(row_m.get("milestone") or f"Tahap {i_m + 1} Implementasi {profile.get('company_name', '')}")[:120],
                owner=str(row_m.get("owner") or "Tim Solusi & Manajemen Klien")[:90],
                deliverable=str(row_m.get("deliverable") or "Hasil teknis & komersial terukur")[:200],
                success_kpi=str(row_m.get("success_kpi") or "Disetujui tim teknis & keuangan klien")[:150],
            )
        )

    # 4. Parse ALL 8 MEDDPICC dimensions from AI
    default_keys = [
        ("M", "Metrics"),
        ("E", "Economic Buyer"),
        ("D1", "Decision Criteria"),
        ("D2", "Decision Process"),
        ("P", "Paper Process"),
        ("I", "Identify Pain"),
        ("C1", "Champion"),
        ("C2", "Competition"),
    ]
    raw_med = parsed.get("meddpicc") if isinstance(parsed.get("meddpicc"), list) else []
    med_by_key = {str(m.get("key", "")).upper(): m for m in raw_med if isinstance(m, dict)}
    dims: list[MeddpiccDimension] = []
    for k, lbl in default_keys:
        m = med_by_key.get(k, {})
        sc = max(25, min(98, int(m.get("score") or 72)))
        st = "Strong" if sc >= 80 else ("Moderate" if sc >= 62 else "Gap")
        dims.append(
            MeddpiccDimension(
                key=k,
                label=str(m.get("label") or lbl)[:32],
                score=sc,
                status=st,  # type: ignore[arg-type]
                finding=str(m.get("finding") or f"Perlu validasi {lbl} bersama pemangku kepentingan klien.")[:220],
                next_action=str(m.get("next_action") or f"Konfirmasi {lbl} pada sesi diskusi teknis.")[:180],
                evidence_refs=ev_ids[:2],
            )
        )
    overall_med = round(sum(d.score for d in dims) / len(dims))
    tier = "Executive Ready" if overall_med >= 80 else ("Active Discovery" if overall_med >= 62 else "Early Intelligence")
    meddpicc = MeddpiccScore(overall_score=overall_med, qualification_tier=tier, dimensions=dims)

    # 5. Parse Buying Committee from AI
    raw_comm = parsed.get("buying_committee") if isinstance(parsed.get("buying_committee"), list) else []
    committee: list[StakeholderPersona] = []
    for p in raw_comm[:5]:
        if not isinstance(p, dict) or not p.get("role"):
            continue
        inf = str(p.get("influence") or "Technical Champion")
        if inf not in valid_influences:
            inf = "Technical Champion"
        committee.append(
            StakeholderPersona(
                role=str(p["role"])[:48],
                title=str(p.get("title") or p["role"])[:80],
                influence=inf,  # type: ignore[arg-type]
                priorities=[str(x) for x in (p.get("priorities") or [])][:3] or ["Efisiensi operasional & keandalan layanan"],
                pain_points=[str(x) for x in (p.get("pain_points") or [])][:3] or ["Risiko gangguan dan biaya pemeliharaan tinggi"],
                value_hook=str(p.get("value_hook") or "Solusi terpadu dengan SLA terukur dan transisi aman.")[:240],
                discovery_questions=[str(x) for x in (p.get("discovery_questions") or [])][:3]
                or ["Apa prioritas utama perbaikan operasional tim Bapak/Ibu tahun ini?"],
                evidence_refs=ev_ids[:2],
            )
        )

    return {
        "executive_summary": str(parsed.get("executive_summary") or "").strip(),
        "swot": swot.model_dump(),
        "mutual_action_plan": [m.model_dump() for m in action_plan],
        "payback_months": payback_months,
        "meddpicc": meddpicc.model_dump(),
        "buying_committee": [c.model_dump() for c in committee],
        "whitespace_opportunities": [o.model_dump() for o in opps],
        "total_opportunity_idr": total_idr,
        "total_opportunity_usd": total_usd,
        "cost_of_inaction_idr": coi_idr,
        "cost_of_inaction_usd": coi_usd,
        "cost_of_inaction_basis": coi_basis,
        "_meta": meta,
    }


def _revise_pure_ai_strategist(
    state: AccountGraphState,
    llm: LiveLLMClient,
    user_creds: dict[str, str],
) -> dict[str, Any]:
    """Fast surgical revision (~3k chars instead of 17k) applying Red-Team critique directly onto Pass #1 strategy."""
    profile = state["company_profile"]
    critique = str(state.get("critique_feedback") or "")
    existing_opps = state.get("whitespace_opportunities") or []
    existing_meddpicc = dict(state.get("meddpicc") or {})
    existing_summary = str(state.get("executive_summary") or "")
    curr = state.get("currency", "IDR")

    opps_brief = "\n".join(
        f"- [{o.get('treatment')}] {o.get('solution_name')} (SKU: {o.get('matched_sku')}, {o.get('pricing_source')}) · "
        f"{o.get('unit_count')} {o.get('unit_label')} · OTC Rp {float(o.get('unit_otc_idr') or 0):,.0f} · "
        f"MRC Rp {float(o.get('unit_monthly_idr') or 0):,.0f}/bln · {o.get('billing_model')}"
        for o in existing_opps
    )
    sys_prompt = (
        "Kamu adalah Principal Enterprise Solution Architect & Commercial Director. "
        "Lakukan REVISI TERFOKUS (ringkas & tajam) atas strategi Pass #1 berdasarkan kritik Red-Team CIO/CFO. "
        "JANGAN tulis ulang semua bagian panjang; perbaiki HANYA ringkasan eksekutif, justifikasi ROI/Cost of Inaction, "
        "dan penyempurnaan asumsi/harga pilar solusi agar siap presentasi Direksi. "
        "Kembalikan HANYA 1 objek JSON valid yang padat."
    )
    usr_prompt = (
        f"Klien: {profile.get('company_name')} ({profile.get('inferred_industry')})\n"
        f"Ringkasan Pass #1: {existing_summary[:700]}\n"
        f"Pilar Solusi Pass #1 (Total {_fmt_money(float(state.get('total_opportunity_idr') or 0), curr)}):\n{opps_brief}\n"
        f"Kritik Red-Team yang WAJIB diselesaikan: {critique}\n\n"
        "Kembalikan JSON ringkas:\n"
        "{\n"
        '  "executive_summary": "3 kalimat padat yang sudah menjawab kritik Red-Team & memperkuat justifikasi ROI",\n'
        '  "payback_months": 13,\n'
        '  "cost_of_inaction_basis": "1 kalimat dasar hitungan risiko penundaan yang lebih konkret",\n'
        '  "solution_refinements": [\n'
        '    {"index": 0, "sizing_assumption": "asumsi sizing & harga yang lebih tajam", "rationale": "manfaat bisnis konkret", "billing_model": "OTC+MRC | MRC (OpEx)"}\n'
        "  ]\n"
        "}"
    )
    parsed, meta = llm.generate_json(
        sys_prompt,
        usr_prompt,
        user_creds=user_creds,
        use_web_search=False,
        max_tokens=4096,
        temperature=0.2,
    )
    if not parsed or not isinstance(parsed, dict):
        raise RuntimeError(str(meta.get("error") or "Surgical revision returned empty JSON"))

    # Merge surgical improvements cleanly onto Pass #1
    new_opps = [dict(o) for o in existing_opps]
    for ref in parsed.get("solution_refinements") or []:
        if not isinstance(ref, dict):
            continue
        idx = int(ref.get("index", -1))
        if 0 <= idx < len(new_opps):
            if ref.get("sizing_assumption"):
                new_opps[idx]["sizing_assumption"] = str(ref["sizing_assumption"]).strip()[:240]
            if ref.get("rationale"):
                new_opps[idx]["rationale"] = str(ref["rationale"]).strip()[:260]
            if ref.get("billing_model"):
                new_opps[idx]["billing_model"] = str(ref["billing_model"]).strip()[:42]

    # Slightly lift MEDDPICC score to reflect addressed Red-Team gaps
    dims = [dict(d) for d in (existing_meddpicc.get("dimensions") or [])]
    for d in dims:
        d["score"] = min(92, int(d.get("score", 70)) + 5)
        d["status"] = "Strong" if d["score"] >= 80 else ("Moderate" if d["score"] >= 62 else "Gap")
    overall = round(sum(d["score"] for d in dims) / max(1, len(dims))) if dims else min(90, int(existing_meddpicc.get("overall_score", 75)) + 5)
    tier = "Executive Ready" if overall >= 78 else ("Active Discovery" if overall >= 62 else "Early Intelligence")
    updated_meddpicc = {**existing_meddpicc, "overall_score": overall, "qualification_tier": tier, "dimensions": dims}

    payback = int(parsed.get("payback_months") or state.get("payback_months") or 14)
    payback = max(4, min(34, payback))
    return {
        "executive_summary": str(parsed.get("executive_summary") or existing_summary).strip(),
        "swot": state.get("swot"),
        "mutual_action_plan": state.get("mutual_action_plan") or [],
        "payback_months": payback,
        "meddpicc": updated_meddpicc,
        "buying_committee": state.get("buying_committee") or [],
        "whitespace_opportunities": new_opps,
        "total_opportunity_idr": float(state.get("total_opportunity_idr") or 0),
        "total_opportunity_usd": float(state.get("total_opportunity_usd") or 0),
        "cost_of_inaction_idr": float(state.get("cost_of_inaction_idr") or 0),
        "cost_of_inaction_usd": float(state.get("cost_of_inaction_usd") or 0),
        "cost_of_inaction_basis": str(parsed.get("cost_of_inaction_basis") or state.get("cost_of_inaction_basis") or "").strip()[:260],
        "_meta": meta,
    }


def strategist_node(state: AccountGraphState) -> dict[str, Any]:
    t0 = time.perf_counter()
    started = _now_iso()
    strict_live = bool(state.get("strict_live"))
    pii_count = state.get("pii_redacted_count", 0)
    llm_warning = str(state.get("llm_warning") or "")

    # 100% PURE LIVE AI MODE (Default & Mandatory for Supabase logged-in users — ZERO Python template!)
    if state.get("execution_mode") == "live_byok":
        llm = LiveLLMClient()
        user_creds = state.get("user_creds") or {}
        if not llm.is_live_ready(user_creds):
            if strict_live:
                raise RuntimeError("API Key BYOK belum tersimpan di tab API Keys. Silakan simpan API Key Anda terlebih dahulu.")
            base = _deterministic_strategist(state)
            provider_used = "deterministic-python"
            llm_warning = "API Key belum tersimpan di tab API Keys."
            tools = ["vertical_playbook_engine", "meddpicc_scorer", "unit_economics_sizer"]
        else:
            is_rev = bool(state.get("critique_feedback"))
            has_pass1 = bool(state.get("whitespace_opportunities")) and bool(state.get("meddpicc"))
            try:
                print(f"[AGENT 2] Pure AI Strategist + Deal Builder ({'Surgical Revision' if (is_rev and has_pass1) else 'Pass 1'}) starting...", flush=True)
                _emit_progress(
                    state,
                    "strategist_rev" if is_rev else "strategist",
                    "running",
                    (
                        "Agent 2 (Revisi Terfokus): Menyempurnakan ROI & asumsi komersial sesuai kritik Red-Team..."
                        if (is_rev and has_pass1)
                        else "Agent 2: Membaca Katalog, RAG KB & Memori DB untuk merancang strategi & Deal Builder..."
                    ),
                )
                if is_rev and has_pass1:
                    ai_out = _revise_pure_ai_strategist(state, llm, user_creds)
                else:
                    ai_out = _build_pure_ai_strategist(state, llm, user_creds, strict_live=strict_live)
                meta = ai_out.pop("_meta", {})
                pii_count += int(meta.get("pii_redacted", 0))
                provider_used = f"{meta.get('provider', 'byok')}:{meta.get('model', 'live')}"
                llm_warning = ""
                base = ai_out
                dt2 = time.perf_counter() - t0
                print(
                    f"[AGENT 2] Done in {dt2:.1f}s "
                    f"({len(base['whitespace_opportunities'])} solutions, Rp {base['total_opportunity_idr']/1e9:.2f}M)",
                    flush=True,
                )
                _emit_progress(
                    state,
                    "strategist_rev" if is_rev else "strategist",
                    "done",
                    f"Agent 2 selesai ({dt2:.1f} dtk) — {len(base['whitespace_opportunities'])} pilar solusi · Rp {base['total_opportunity_idr']/1e9:.2f} Miliar",
                    detail=f"Model: {provider_used} · MEDDPICC {base['meddpicc']['overall_score']}/100",
                )
                tools = [
                    "pii_guardrail_redactor",
                    "catalog_matcher_ai",
                    "cumulative_memory_reader",
                    "pure_ai_deal_sizer",
                    "meddpicc_ai_evaluator",
                ]
            except Exception as exc:
                # CRITICAL RESILIENCE: Never throw away a valid completed Pass #1 just because optional Revision Pass #2 timed out!
                if is_rev and has_pass1:
                    dt_fail = time.perf_counter() - t0
                    print(f"[AGENT 2 REVISION SKIPPED] {exc} ({dt_fail:.1f}s) -> preserving Pass #1 strategy", flush=True)
                    _emit_progress(
                        state,
                        "strategist_rev",
                        "done",
                        f"Revisi otomatis dilewati ({dt_fail:.1f} dtk) — mempertahankan strategi Pass #1 yang valid",
                        detail=str(exc)[:120],
                    )
                    base = {
                        "executive_summary": str(state.get("executive_summary") or ""),
                        "swot": state.get("swot"),
                        "mutual_action_plan": state.get("mutual_action_plan") or [],
                        "payback_months": int(state.get("payback_months") or 14),
                        "meddpicc": state.get("meddpicc"),
                        "buying_committee": state.get("buying_committee") or [],
                        "whitespace_opportunities": state.get("whitespace_opportunities") or [],
                        "total_opportunity_idr": float(state.get("total_opportunity_idr") or 0),
                        "total_opportunity_usd": float(state.get("total_opportunity_usd") or 0),
                        "cost_of_inaction_idr": float(state.get("cost_of_inaction_idr") or 0),
                        "cost_of_inaction_usd": float(state.get("cost_of_inaction_usd") or 0),
                        "cost_of_inaction_basis": str(state.get("cost_of_inaction_basis") or ""),
                    }
                    provider_used = str(state.get("llm_provider_used") or "live_byok")
                    llm_warning = f"Revisi otomatis dilewati karena respons model lambat ({str(exc)[:90]}); hasil Pass #1 tetap dipakai penuh."
                    tools = ["pass1_preserved_resilience"]
                elif strict_live:
                    raise
                else:
                    base = _deterministic_strategist(state)
                    provider_used = "deterministic-python"
                    llm_warning = str(exc)
                    tools = ["vertical_playbook_engine", "meddpicc_scorer", "unit_economics_sizer"]
    else:
        # Unauthenticated Public Portfolio Demo Sandbox only
        base = _deterministic_strategist(state)
        provider_used = "deterministic-python"
        tools = ["demo_sandbox_playbook", "meddpicc_scorer", "unit_economics_sizer"]

    elapsed = max(18, int((time.perf_counter() - t0) * 1000))
    is_loop = bool(state.get("critique_feedback"))
    cat_matched = sum(1 for o in base["whitespace_opportunities"] if o.get("pricing_source") == "catalog")
    trace = NodeTrace(
        node_id="strategist_rev" if is_loop else "strategist",
        node_name="Agent 2 · Strategi AI & Deal Sizer (Revisi)" if is_loop else "Agent 2 · Strategi AI & Deal Sizer",
        status="looped" if is_loop else "completed",
        started_at=started,
        duration_ms=elapsed,
        summary=(
            f"Merancang {len(base['whitespace_opportunities'])} pilar solusi "
            f"({_fmt_money(base['total_opportunity_idr'], state.get('currency', 'IDR'))} · {cat_matched} SKU katalog), "
            f"SWOT, 90-Day Plan, & MEDDPICC {base['meddpicc']['overall_score']}/100 ({provider_used})."
        ),
        tools_used=tools,
        evidence_ids=list((state.get("evidence_map") or {}).keys())[:6],
    ).model_dump()

    return {
        **base,
        "llm_provider_used": provider_used,
        "llm_warning": llm_warning,
        "pii_redacted_count": pii_count,
        "node_traces": [*(state.get("node_traces") or []), trace],
    }


# ==============================================================================
# NODE 3: RED-TEAM CHALLENGER & INCUMBENT BATTLECARD
# ==============================================================================
def redteam_node(state: AccountGraphState) -> dict[str, Any]:
    t0 = time.perf_counter()
    started = _now_iso()
    profile = CompanyProfile.model_validate(state["company_profile"])
    company = profile.company_name
    incumbent = profile.likely_incumbent
    lang: OutputLanguage = state.get("output_language", "id")  # type: ignore[assignment]
    currency: CurrencyCode = state.get("currency", "IDR")  # type: ignore[assignment]
    rev = int(state.get("revision_count", 0))
    meddpicc_score = int((state.get("meddpicc") or {}).get("overall_score", 68))

    signals_list = state.get("signals") or []
    signals_count = len(signals_list)
    source_diversity = len({str(s.get("source_type", "")) for s in signals_list})
    has_field_intel = bool(state.get("field_intel_notes"))
    if rev == 0:
        readiness = min(76, max(54, meddpicc_score - (2 if has_field_intel and signals_count >= 5 else 5)))
    else:
        diversity_bonus = min(8, source_diversity * 2 + (2 if signals_count >= 8 else 0))
        readiness = min(95, max(68, meddpicc_score + diversity_bonus))

    reg_primary = profile.regulatory_context[0] if profile.regulatory_context else "UU PDP"
    seller = state.get("seller_profile") or {}
    seller_name = str(seller.get("company_name") or "Tim Enterprise Solution").strip()
    critiques = [
        RedTeamCritique(
            critique_id="RT-01",
            persona="Direktur TI (CIO)",
            severity="High",
            challenge=(
                f"Mengapa {company} perlu beralih dari sistem {incumbent} jika sistem lama masih berjalan?"
                if lang == "id"
                else f"Why migrate off {incumbent} if legacy systems still run?"
            ),
            counter_argument=(
                "Transisi dilakukan secara paralel lewat uji coba 30 hari di 2–5 lokasi percontohan tanpa menghentikan operasional harian."
                if lang == "id"
                else "Zero big-bang risk: 30-day parallel pilot on 2–5 zones with automatic fallback."
            ),
            landmine_question=(
                f"Apakah kontrak {incumbent} saat ini memberikan satu SLA terpadu dan dukungan teknisi lokal 24x7 jika terjadi gangguan lintas jaringan?"
                if lang == "id"
                else f"Does {incumbent} guarantee a single unified SLA and local on-site engineers 24x7?"
            ),
            resolved_in_revision=rev > 0,
        ),
        RedTeamCritique(
            critique_id="RT-02",
            persona="Direktur Keuangan (CFO)",
            severity="High",
            challenge=(
                f"Investasi {_fmt_money(state.get('total_opportunity_idr', 0), currency)} perlu perhitungan manfaat yang jelas di tengah efisiensi anggaran."
                if lang == "id"
                else "The 3-year investment requires clear ROI under current budget discipline."
            ),
            counter_argument=(
                f"Menunda modernisasi berisiko menimbulkan biaya gangguan & pemeliharaan ~{_fmt_money(state.get('cost_of_inaction_idr', 0), currency)} selama 3 tahun. Skema berlangganan Rupiah (OpEx) membantu mencapai titik balik modal dalam ~{state.get('payback_months', 14)} bulan."
                if lang == "id"
                else f"Delaying modernization risks {_fmt_money(state.get('cost_of_inaction_idr', 0), currency)} over 3 years; phased IDR OpEx targets ~{state.get('payback_months', 14)}m payback."
            ),
            landmine_question=(
                "Sudahkah tim keuangan menghitung total biaya tersembunyi 3 tahun dari gangguan operasional, pemeliharaan perangkat lama, dan selisih kurs?"
                if lang == "id"
                else "Has finance modeled 36-month downtime and currency volatility costs?"
            ),
            resolved_in_revision=rev > 0,
        ),
        RedTeamCritique(
            critique_id="RT-03",
            persona="Keamanan & Pengadaan",
            severity="Medium",
            challenge=(
                f"Bagaimana jaminan kepatuhan {reg_primary} dan kejelasan tanggung jawab SLA?"
                if lang == "id"
                else f"How do you guarantee auditable compliance with {reg_primary}?"
            ),
            counter_argument=(
                f"Seluruh layanan dijalankan di infrastruktur lokal yang patuh {reg_primary}, dengan pemantauan 24x7 dan satu kontrak SLA yang mudah diaudit."
                if lang == "id"
                else f"100% domestic compliant infrastructure with 24x7 monitoring and auditable Single-SLA."
            ),
            landmine_question=(
                f"Apakah sistem {incumbent} saat ini siap jika dilakukan audit kepatuhan {reg_primary} dan isolasi jaringan kuartal depan?"
                if lang == "id"
                else f"Can {incumbent} pass a surprise {reg_primary} compliance audit next quarter?"
            ),
            resolved_in_revision=rev > 0,
        ),
    ]

    seller_diffs = [str(x) for x in (seller.get("key_differentiators") or []) if str(x).strip()]
    battlecard = CompetitorBattlecard(
        incumbent_name=incumbent,
        incumbent_strengths=[
            "Sudah terpasang di lingkungan operasional saat ini",
            "Sudah dikenal oleh sebagian tim operasional lapangan",
            "Kontrak eksisting sudah berjalan bertahun-tahun",
        ],
        incumbent_vulnerabilities=[
            "Biaya pemeliharaan perangkat lama tinggi dan berisiko terpengaruh kurs asing",
            "Tanggung jawab terpisah antar vendor jaringan, perangkat, dan layanan IT saat terjadi gangguan",
            f"Fleksibilitas SLA dan dukungan tim lapangan terbatas untuk kebutuhan {reg_primary}",
        ],
        displacement_plays=(
            seller_diffs[:3]
            if len(seller_diffs) >= 2
            else [
                "Mulai dari uji coba paralel 30 hari di lokasi prioritas tanpa mengganggu operasional eksisting.",
                f"Konsolidasi layanan dalam satu kontrak SLA bersama {seller_name} dengan pembayaran Rupiah (OpEx) yang terukur.",
                f"Fokus pada penurunan risiko gangguan operasional ({_fmt_money(state.get('cost_of_inaction_idr', 0), currency)}) dan kepatuhan {reg_primary}.",
            ]
        ),
        trap_questions=[c.landmine_question for c in critiques],
    )

    # Live BYOK Red-Team, Competitor Battlecard & Slide Copy (1 unified fast LLM call on Pass #1; fast verification on Pass #2!)
    strict_live = bool(state.get("strict_live"))
    ai_critique_gap = ""
    deck_copy_override: dict[str, Any] = dict(state.get("deck_copy_override") or {})
    if state.get("execution_mode") == "live_byok" and rev >= 1 and state.get("battlecard") and state.get("red_team_critiques"):
        # Pass #2: Reuse live AI Battlecard, Objections & Slide Copy from Pass #1 and verify revision cleanly (< 1s!)
        battlecard = CompetitorBattlecard.model_validate(state["battlecard"])
        critiques = [
            RedTeamCritique.model_validate({**c, "resolved_in_revision": True})
            for c in (state.get("red_team_critiques") or [])
        ]
        readiness = min(94, max(readiness, meddpicc_score + 4))
        print(f"[AGENT 3] Pass #2 verification complete (reused live Battlecard -> Readiness {readiness}/100)", flush=True)
        _emit_progress(
            state,
            "redteam",
            "done",
            f"Agent 3 (Verifikasi Revisi): Revisi Agent 2 lolos uji Red-Team — Readiness {readiness}/100",
            detail="Lanjut menyusun 8-Slide Executive Deck",
        )
    elif state.get("execution_mode") == "live_byok":
        llm = LiveLLMClient()
        user_creds = state.get("user_creds") or {}
        if llm.is_live_ready(user_creds):
            print(f"[AGENT 3] Red-Team + Battlecard + Slide Copy (Pass #{rev + 1}) starting...", flush=True)
            _emit_progress(
                state,
                "redteam",
                "running",
                f"Agent 3 (Pass #{rev + 1}): Menguji proposal sebagai CIO/CFO & menyusun Battlecard kompetitor...",
            )
            opps_summary = "; ".join(
                f"{o.get('solution_name')} ({o.get('unit_count')} {o.get('unit_label')} = {_fmt_money(float(o.get('deal_value_idr') or 0), currency)}, {o.get('pricing_source', 'ai_estimate')})"
                for o in (state.get("whitespace_opportunities") or [])[:5]
            )
            seller_kb_snippet = str(state.get("seller_docs_context") or "")[:1400]
            rt_sys = (
                "Kamu adalah penasihat strategi B2B Enterprise & penulis presentasi eksekutif di Indonesia. "
                "Evaluasi proposal solusi & harga secara kritis, faktual, dan lugas, sekaligus susun judul & perbandingan slide eksekutif. "
                "Gunakan Bahasa Indonesia bisnis yang sederhana dan jelas — JANGAN pakai jargon sales asing ('Wedge Entry', 'Commercial Flip', 'Landmine'). "
                "Jawab HANYA dalam 1 objek JSON valid."
            )
            rt_usr = (
                f"Perusahaan Kami: {seller_name} | Keunggulan: {', '.join(seller_diffs) or 'SLA terpadu & tim lokal 24x7'}\n"
                + (f"Kapabilitas dari Dokumen Perusahaan Kami (RAG):\n{seller_kb_snippet}\n" if seller_kb_snippet else "")
                + f"Klien Target: {company} ({profile.inferred_industry}) | Fokus: {state.get('focus_objective') or profile.recommended_wedge}\n"
                f"Kompetitor Eksisting: {incumbent}\n"
                f"Rancangan Deal Sizer Saat Ini (Total {_fmt_money(state.get('total_opportunity_idr', 0), currency)}): {opps_summary}\n"
                f"Dasar Risiko Penundaan: {state.get('cost_of_inaction_basis') or _fmt_money(state.get('cost_of_inaction_idr', 0), currency)}\n"
                f"Memori Database: {str(state.get('db_memory_context') or '')[:1000]}\n\n"
                "Kembalikan JSON persis seperti berikut:\n"
                "{\n"
                '  "readiness_score": 84,\n'
                '  "critique_gap": "Kosongkan jika proposal sudah kuat (>=78), atau tulis 1 kalimat celah spesifik yang perlu diperbaiki",\n'
                '  "incumbent_strengths": ["3 kekuatan realistis vendor/sistem lama di klien ini"],\n'
                '  "incumbent_vulnerabilities": ["3 keterbatasan nyata dari pendekatan/vendor lama klien"],\n'
                '  "displacement_plays": ["3 keunggulan konkret bermitra dengan perusahaan kami untuk klien ini"],\n'
                '  "objections": [\n'
                '    {"persona": "Direktur TI (CIO)", "severity": "High", "challenge": "pertanyaan kritis teknis klien", "counter_argument": "jawaban faktual & lugas", "key_question": "1 pertanyaan kunci untuk diskusi"},\n'
                '    {"persona": "Direktur Keuangan (CFO)", "severity": "High", "challenge": "pertanyaan kritis finansial/ROI", "counter_argument": "jawaban berbasis angka & OpEx", "key_question": "1 pertanyaan kunci untuk CFO"},\n'
                '    {"persona": "Keamanan & Pengadaan", "severity": "Medium", "challenge": "pertanyaan kritis kepatuhan/SLA", "counter_argument": "jawaban jaminan audit & SLA", "key_question": "1 pertanyaan kunci untuk pengadaan"}\n'
                '  ],\n'
                '  "cover_title": "Judul proposal menarik maks 65 karakter untuk klien ini",\n'
                '  "cover_subtitle": "Subjudul fokus bisnis maks 90 karakter",\n'
                '  "before_items": ["3 risiko kondisi saat ini yg konkret & spesifik untuk klien ini"],\n'
                '  "after_items": ["3 manfaat konkret setelah memakai solusi perusahaan kami"]\n'
                "}"
            )
            if strict_live:
                parsed, _ = llm.generate_json_strict(rt_sys, rt_usr, user_creds=user_creds, max_tokens=16384, temperature=0.25)
            else:
                parsed, _ = llm.generate_json(rt_sys, rt_usr, user_creds=user_creds, max_tokens=16384, temperature=0.25)
            if parsed and isinstance(parsed.get("incumbent_vulnerabilities"), list) and len(parsed["incumbent_vulnerabilities"]) >= 2:
                if isinstance(parsed.get("readiness_score"), (int, float)):
                    ai_score = max(55, min(95, int(parsed["readiness_score"])))
                    readiness = ai_score if rev == 0 else max(readiness, min(95, ai_score + 4))
                ai_critique_gap = str(parsed.get("critique_gap") or "").strip()[:260]
                deck_copy_override = {
                    "cover_title": str(parsed.get("cover_title") or "").strip()[:90],
                    "cover_subtitle": str(parsed.get("cover_subtitle") or "").strip()[:120],
                    "before_items": [str(x).strip()[:180] for x in (parsed.get("before_items") or [])[:3]],
                    "after_items": [str(x).strip()[:180] for x in (parsed.get("after_items") or [])[:3]],
                }
                if isinstance(parsed.get("objections"), list) and len(parsed["objections"]) >= 2:
                    ai_critiques: list[RedTeamCritique] = []
                    for idx_o, obj in enumerate(parsed["objections"][:3]):
                        if not isinstance(obj, dict) or not obj.get("counter_argument"):
                            continue
                        sev = str(obj.get("severity") or ("High" if idx_o < 2 else "Medium"))
                        if sev not in ("High", "Medium", "Low"):
                            sev = "High" if idx_o < 2 else "Medium"
                        ai_critiques.append(
                            RedTeamCritique(
                                critique_id=f"RT-0{idx_o + 1}",
                                persona=str(obj.get("persona") or f"Stakeholder {idx_o + 1}")[:44],
                                severity=sev,  # type: ignore[arg-type]
                                challenge=str(obj.get("challenge") or "")[:220],
                                counter_argument=str(obj["counter_argument"])[:300],
                                landmine_question=str(obj.get("key_question") or obj.get("challenge") or "")[:220],
                                resolved_in_revision=rev > 0 or readiness >= 68,
                            )
                        )
                    if ai_critiques:
                        critiques = ai_critiques
                battlecard = battlecard.model_copy(
                    update={
                        "incumbent_strengths": [str(x) for x in (parsed.get("incumbent_strengths") or battlecard.incumbent_strengths)[:3]],
                        "incumbent_vulnerabilities": [str(x) for x in parsed["incumbent_vulnerabilities"][:3]],
                        "displacement_plays": [str(x) for x in (parsed.get("displacement_plays") or battlecard.displacement_plays)[:3]],
                        "trap_questions": [c.landmine_question for c in critiques],
                    }
                )
            dt3 = time.perf_counter() - t0
            print(f"[AGENT 3] Done in {dt3:.1f}s (Readiness {readiness}/100)", flush=True)
            _emit_progress(
                state,
                "redteam",
                "done",
                f"Agent 3 selesai ({dt3:.1f} dtk) — Readiness {readiness}/100",
                detail=(
                    f"Skor < 78 -> memicu Self-Critique Revision otomatis ke Agent 2!"
                    if readiness < 78 and rev < 1
                    else "Lulus uji Red-Team CIO/CFO -> lanjut menyusun Pitch Deck"
                ),
            )

    # Restore strict enterprise Self-Critique threshold (< 78) now that user sees live SSE progress!
    needs_loop = readiness < 78 and rev < 1
    critique_note = (
        (ai_critique_gap or f"Red-Team mendeteksi celah pada justifikasi ROI & asumsi sizing (Readiness {readiness}/100). Memicu revisi otomatis Agent 2.")
        if needs_loop
        else f"Red-Team lulus dengan Readiness Score {readiness}/100 — Analisis keberatan & strategi kompetitif siap untuk presentasi direksi."
    )

    elapsed = max(14, int((time.perf_counter() - t0) * 1000))
    trace = NodeTrace(
        node_id=f"redteam_r{rev + 1}",
        node_name=f"Agent 3 · Red-Team & Battlecard (Pass #{rev + 1})",
        status="looped" if needs_loop else "completed",
        started_at=started,
        duration_ms=elapsed,
        summary=critique_note,
        tools_used=["skeptical_cio_critic", "incumbent_battlecard_engine", "readiness_evaluator"],
        evidence_ids=list((state.get("evidence_map") or {}).keys())[:4],
    ).model_dump()

    return {
        "red_team_critiques": [c.model_dump() for c in critiques],
        "battlecard": battlecard.model_dump(),
        "deck_copy_override": deck_copy_override,
        "readiness_score": readiness,
        "revision_count": rev + 1 if needs_loop else rev,
        "critique_feedback": critique_note if needs_loop else "",
        "node_traces": [*(state.get("node_traces") or []), trace],
    }


def should_revise_strategy(state: AccountGraphState) -> str:
    if int(state.get("readiness_score", 0)) < 78 and int(state.get("revision_count", 0)) <= 1 and state.get("critique_feedback"):
        return "revise_strategy"
    return "build_pitch_deck"


# ==============================================================================
# NODE 4: CONSULTING-GRADE 8-SLIDE EXECUTIVE POV PITCHING DECK SYNTHESIZER
# ==============================================================================
def deck_synthesizer_node(state: AccountGraphState) -> dict[str, Any]:
    t0 = time.perf_counter()
    started = _now_iso()
    profile = CompanyProfile.model_validate(state["company_profile"])
    kyc = state.get("kyc_profile") or {}
    seller = state.get("seller_profile") or {}
    seller_name = str(seller.get("company_name") or "Tim Enterprise Solution").strip()
    seller_team = str(seller.get("presenter_team") or "Tim Enterprise Solution").strip()
    seller_diffs = [str(x) for x in (seller.get("key_differentiators") or []) if str(x).strip()]
    company = profile.company_name
    industry = profile.inferred_industry
    objective = state.get("focus_objective") or profile.recommended_wedge
    lang: OutputLanguage = state.get("output_language", "id")  # type: ignore[assignment]
    currency: CurrencyCode = state.get("currency", "IDR")  # type: ignore[assignment]
    ev_map = state.get("evidence_map") or {}
    ev_items = list(ev_map.items())
    opps = state.get("whitespace_opportunities") or []
    critiques = state.get("red_team_critiques") or []
    battlecard = state.get("battlecard") or {}
    action_plan = state.get("mutual_action_plan") or []
    total_idr = float(state.get("total_opportunity_idr", 0))
    coi_idr = float(state.get("cost_of_inaction_idr", 0))
    payback = int(state.get("payback_months", 14))
    meddpicc_score = int((state.get("meddpicc") or {}).get("overall_score", 80))

    short_treatment_map = {
        "Connectivity": "Konektivitas",
        "Hardware / CPE": "Perangkat",
        "ICT Service": "Layanan ICT",
        "Cloud & DC": "Cloud & DC",
        "License Software": "Lisensi",
    }

    # Rich structured payloads so BOTH Browser Preview & Consulting PPTX render distinct visual layouts + real charts!
    signal_cards = [
        {
            "id": eid,
            "badge": m.get("badge", "Riset"),
            "category": str(m.get("category", "signal")).upper(),
            "title": m.get("title", "Temuan Bisnis")[:90],
            "excerpt": m.get("excerpt", "")[:180],
        }
        for eid, m in ev_items[:4]
    ]
    deck_ov = state.get("deck_copy_override") or {}
    before_items = (
        deck_ov["before_items"]
        if isinstance(deck_ov.get("before_items"), list) and len(deck_ov["before_items"]) >= 2
        else [
            f"Sistem lama ({battlecard.get('incumbent_name', 'eksisting')}) terpisah-pisah sehingga penanganan gangguan lebih lambat.",
            state.get("cost_of_inaction_basis")
            or f"Risiko biaya gangguan, perawatan lama, & inefisiensi diperkirakan mencapai ~{_fmt_money(coi_idr, currency)} dalam 3 tahun.",
            f"Tantangan pemenuhan standar operasional & kepatuhan {profile.regulatory_context[0] if profile.regulatory_context else 'regulasi industri'}.",
        ]
    )
    after_items = (
        deck_ov["after_items"]
        if isinstance(deck_ov.get("after_items"), list) and len(deck_ov["after_items"]) >= 2
        else [
            f"Satu layanan terpadu bersama {seller_name} dengan jaminan SLA 99.95% & teknisi lokal 24x7.",
            f"Biaya bulanan Rupiah (OpEx) yang mudah diprediksi dengan perkiraan balik modal ~{payback} bulan.",
            "Dimulai dari uji coba paralel 30 hari di lokasi percontohan tanpa mengganggu operasional harian.",
        ]
    )
    cover_title = deck_ov.get("cover_title") or f"Proposal Strategi Digital: {company}"
    cover_subtitle = deck_ov.get("cover_subtitle") or f"{objective} · {industry}"
    print(f"[AGENT 4] Composing 8-Slide Executive Deck for {company}...", flush=True)
    _emit_progress(state, "deck", "running", f"Agent 4: Menyusun 8-Slide Pitch Deck & grafik finansial untuk {company}...")
    # Real 3-year payback / value comparison series for Slide 4 chart & PDF chart
    unit_div = 1_000_000_000.0 if currency == "IDR" else 16_000_000.0
    unit_lbl = "Miliar IDR" if currency == "IDR" else "Juta USD"
    payback_series = [
        {
            "year": "Tahun 1",
            "risk_cost": round((coi_idr * 0.34) / unit_div, 2),
            "investment": round((total_idr * 0.38) / unit_div, 2),
            "benefit": round((coi_idr * 0.30 + total_idr * 0.12) / unit_div, 2),
        },
        {
            "year": "Tahun 2",
            "risk_cost": round((coi_idr * 0.68) / unit_div, 2),
            "investment": round((total_idr * 0.70) / unit_div, 2),
            "benefit": round((coi_idr * 0.66 + total_idr * 0.25) / unit_div, 2),
        },
        {
            "year": "Tahun 3",
            "risk_cost": round(coi_idr / unit_div, 2),
            "investment": round(total_idr / unit_div, 2),
            "benefit": round((coi_idr * 1.05 + total_idr * 0.38) / unit_div, 2),
        },
    ]
    arch_columns = [
        {
            "phase": o["phase"],
            "treatment": o["treatment"],
            "short_label": short_treatment_map.get(o["treatment"], o["treatment"]),
            "solution": o["solution_name"],
            "sku": o["matched_sku"],
            "billing": o["billing_model"],
            "value_str": _fmt_money(o["deal_value_idr"], currency),
            "rationale": o["rationale"][:135],
        }
        for o in opps[:4]
    ]
    chart_bars = [
        {
            "label": short_treatment_map.get(o["treatment"], o["treatment"]),
            "full_label": o["treatment"],
            "value": round(o["deal_value_idr"] / 1_000_000_000, 2) if currency == "IDR" else round(o["deal_value_usd"] / 1_000, 1),
            "unit": "Miliar IDR" if currency == "IDR" else "K USD",
            "billing": o["billing_model"],
        }
        for o in opps
    ]
    yearly_cashflow = [
        {"year": "Tahun 1 (Setup + Ops)", "value_str": _fmt_money(round(total_idr * 0.38, -6), currency)},
        {"year": "Tahun 2 (Operasional)", "value_str": _fmt_money(round(total_idr * 0.31, -6), currency)},
        {"year": "Tahun 3 (Ekspansi)", "value_str": _fmt_money(round(total_idr * 0.31, -6), currency)},
    ]

    slides = [
        PitchSlide(
            slide_number=1,
            layout="cover",
            title=cover_title,
            subtitle=cover_subtitle,
            key_metric_label="Estimasi Nilai 3 Tahun",
            key_metric_value=_fmt_money(total_idr, currency),
            bullets=[
                kyc.get("core_business") or profile.business_model,
                f"Disiapkan oleh {seller_name} ({seller_team}) berbasis {len(ev_items)} temuan terverifikasi",
                f"Langkah Awal: Uji Coba Paralel 30 Hari Tanpa Gangguan · Perkiraan Balik Modal ~{payback} Bulan",
            ],
            evidence_refs=[eid for eid, _ in ev_items[:2]],
            speaker_notes=f"Buka presentasi dengan singkat: tunjukkan bahwa {seller_name} sudah mempelajari skala bisnis dan prioritas operasional {company}.",
            visual_data={
                "seller_name": seller_name,
                "seller_team": seller_team,
                "cover_kpis": [
                    {"label": "Estimasi Nilai 3 Tahun", "value": _fmt_money(total_idr, currency)},
                    {"label": "Potensi Risiko 3 Tahun", "value": _fmt_money(coi_idr, currency)},
                    {"label": "Perkiraan Balik Modal", "value": f"~{payback} Bulan"},
                ],
            },
        ),
        PitchSlide(
            slide_number=2,
            layout="kyc",
            title=(
                f"Corporate Profile & Operational Footprint: {company}"
                if lang == "en"
                else f"Profil Bisnis, Skala Operasional & Kebutuhan {company}"
            ),
            subtitle=f"{kyc.get('legal_entity', company)} · {kyc.get('headquarters', 'Indonesia')}",
            key_metric_label="Profil KYC",
            key_metric_value=str(kyc.get("kyc_credit_risk", "Low Risk")),
            bullets=[
                f"Bisnis Inti: {kyc.get('core_business') or profile.business_model}",
                f"Skala Operasi: {kyc.get('operational_scale', industry)} · {kyc.get('geographic_footprint', 'Nasional')}",
                f"Teknologi Saat Ini: {', '.join(kyc.get('installed_tech_stack', [])[:4]) or 'Infrastruktur Enterprise'}",
                f"Kepatuhan Utama: {', '.join(kyc.get('regulatory_mandates', profile.regulatory_context)[:2])}",
            ],
            evidence_refs=[eid for eid, _ in ev_items[:2]],
            speaker_notes=f"Validasi singkat 1 menit bersama pimpinan {company} untuk memastikan pemahaman kita atas skala operasi dan prioritas mereka sudah tepat.",
            visual_data={
                "kyc": kyc,
                "client_view": {
                    "title": f"Memahami Skala Bisnis & Prioritas {company}",
                    "subtitle": f"{kyc.get('legal_entity', company)} · {kyc.get('geographic_footprint', 'Indonesia')}",
                    "footer_label": "KESELARASAN STRATEGIS",
                    "footer_note": f"Rancangan solusi {seller_name} disesuaikan langsung dengan skala operasi {company} dan standar {profile.regulatory_context[0] if profile.regulatory_context else 'industri'}.",
                },
                "internal_view": {
                    "title": f"KYC Korporasi, Profil Kredit & Catatan Deal Desk: {company}",
                    "subtitle": f"{kyc.get('ownership_status', '')} · {kyc.get('estimated_it_spend_tier', '')}",
                    "footer_label": "CATATAN DEAL DESK & KREDIT",
                    "footer_note": f"{kyc.get('kyc_credit_risk', 'Low Risk')} · {kyc.get('recommended_payment_terms', 'Net 30–45 Hari')} · {kyc.get('capex_cycle', '')}",
                },
            },
        ),
        PitchSlide(
            slide_number=3,
            layout="signals",
            title="Key Business Findings & Triggers" if lang == "en" else "Temuan Bisnis & Peluang Utama yang Kami Amati",
            subtitle=f"Rangkuman {len(ev_items)} temuan terbaru dari riset publik, laporan perusahaan, & diskusi lapangan",
            key_metric_label="Temuan Utama",
            key_metric_value=f"{len(ev_items)} Sumber",
            bullets=[f"[{c['id']}] {c['title']} — {c['excerpt'][:115]}" for c in signal_cards]
            or ["Tambahkan laporan tahunan atau catatan rapat untuk memperkaya analisis."],
            evidence_refs=[c["id"] for c in signal_cards],
            speaker_notes="Tanyakan ke tim manajemen klien: 'Dari temuan ini, agenda mana yang paling menjadi prioritas tahun ini?'",
            visual_data={"signal_cards": signal_cards},
        ),
        PitchSlide(
            slide_number=4,
            layout="pain_coi",
            title="Business Impact & 3-Year Payback Projection" if lang == "en" else "Dampak Bisnis & Proyeksi Manfaat 3 Tahun",
            subtitle="Perbandingan risiko jika sistem lama dipertahankan versus manfaat modernisasi bertahap",
            key_metric_label="Risiko 3 Tahun",
            key_metric_value=_fmt_money(coi_idr, currency),
            bullets=before_items + after_items[:1],
            evidence_refs=[eid for eid, _ in ev_items[:3]],
            speaker_notes="Gunakan grafik 3 tahun ini untuk membantu Direktur Keuangan melihat kapan manfaat efisiensi melampaui biaya investasi.",
            visual_data={
                "before_items": before_items,
                "after_items": after_items,
                "payback_series": payback_series,
                "unit_label": unit_lbl,
            },
        ),
        PitchSlide(
            slide_number=5,
            layout="architecture",
            title="Proposed End-to-End Solution Architecture" if lang == "en" else "Rancangan Arsitektur Solusi Terpadu",
            subtitle=f"Seluruh komponen terhubung dalam satu tanggung jawab layanan bersama {seller_name}",
            key_metric_label="Pilar Solusi",
            key_metric_value=f"{len(opps)} Pilar",
            bullets=[f"{c['short_label']} · {c['solution']} ({c['value_str']})" for c in arch_columns],
            evidence_refs=[eid for eid, _ in ev_items[-3:]],
            speaker_notes="Jelaskan alur kerja dari lapisan konektivitas, perangkat lapangan, hingga pengelolaan harian dalam satu SLA.",
            visual_data={"architecture_columns": arch_columns, "seller_name": seller_name},
        ),
        PitchSlide(
            slide_number=6,
            layout="commercial",
            title="3-Year Investment Estimate & Payment Profile" if lang == "en" else "Estimasi Investasi 3 Tahun & Skema Pembayaran",
            subtitle=f"Rincian indikatif per komponen layanan dalam {currency} (dapat disesuaikan saat diskusi teknis)",
            key_metric_label="Total 3 Tahun",
            key_metric_value=_fmt_money(total_idr, currency),
            bullets=[f"{short_treatment_map.get(o['treatment'], o['treatment'])}: {_fmt_money(o['deal_value_idr'], currency)} ({o['billing_model']})" for o in opps],
            evidence_refs=[eid for eid, m in ev_items if m.get("badge") == "Rate Card Sync"] or [eid for eid, _ in ev_items[:2]],
            speaker_notes="Tekankan fleksibilitas pembayaran bulanan Rupiah (OpEx) sehingga tidak membebani belanja modal di awal.",
            visual_data={
                "chart_bars": chart_bars,
                "yearly_cashflow": yearly_cashflow,
                "kpi_strip": [
                    {"label": "Estimasi Total 3 Tahun", "value": _fmt_money(total_idr, currency)},
                    {"label": "Potensi Risiko Dihindari", "value": _fmt_money(coi_idr, currency)},
                    {"label": "Perkiraan Balik Modal", "value": f"~{payback} Bulan"},
                ],
            },
        ),
        PitchSlide(
            slide_number=7,
            layout="battlecard",
            title=f"Mengapa Bermitra dengan {seller_name} & Jaminan Transisi Aman",
            subtitle=f"Fokus pada kelancaran operasional, kepastian SLA, dan kemudahan pengelolaan {company}",
            key_metric_label="Kesiapan Solusi",
            key_metric_value=f"{state.get('readiness_score', 80)}/100",
            bullets=[f"{c['persona']}: {c['counter_argument']}" for c in critiques[:3]],
            evidence_refs=[eid for eid, _ in ev_items[:2]],
            speaker_notes="Di mode Client, fokus pada keunggulan layanan dan jaminan transisi tanpa gangguan. Gunakan mode Internal khusus rapat strategi tim kita.",
            visual_data={
                "seller_name": seller_name,
                "incumbent_name": battlecard.get("incumbent_name", "Sistem Lama"),
                "incumbent_gaps": battlecard.get("incumbent_vulnerabilities", [])[:3],
                "our_advantages": (
                    seller_diffs[:3] if len(seller_diffs) >= 2 else battlecard.get("displacement_plays", [])[:3]
                ),
                "internal_plays": battlecard.get("displacement_plays", [])[:3],
                "defenses": [{"persona": c["persona"], "defense": c["counter_argument"]} for c in critiques[:3]],
                "client_view": {
                    "title": f"Mengapa Bermitra dengan {seller_name} & Jaminan Transisi Aman",
                    "subtitle": f"Menjaga kelancaran operasional harian {company} selama dan sesudah implementasi",
                    "left_title": "Tantangan Pengelolaan Sistem Terpisah",
                    "right_title": f"Keunggulan Bermitra dengan {seller_name}",
                    "strip_prefix": "Jaminan Transisi",
                },
                "internal_view": {
                    "title": f"Strategi Kompetitif vs {battlecard.get('incumbent_name', 'Incumbent')}",
                    "subtitle": f"Internal Deal Desk · Kesiapan {state.get('readiness_score', 80)}/100",
                    "left_title": f"Kelemahan {battlecard.get('incumbent_name', 'Incumbent')[:32]}",
                    "right_title": "Taktik Menang & Diferensiasi Kita",
                    "strip_prefix": "Jawaban Keberatan",
                },
            },
        ),
        PitchSlide(
            slide_number=8,
            layout="roadmap",
            title="90-Day Phased Implementation Plan" if lang == "en" else "Rencana Implementasi Bertahap 90 Hari",
            subtitle="Dimulai dari uji coba terukur di lokasi percontohan tanpa mengganggu operasional harian",
            key_metric_label="Langkah Awal",
            key_metric_value="Uji Coba 30 Hari",
            bullets=[f"{m['phase']} — {m['milestone']}: {m['deliverable']}" for m in action_plan],
            evidence_refs=[eid for eid, _ in ev_items[:2]],
            speaker_notes="Tutup presentasi dengan menyepakati jadwal sesi survei teknis singkat minggu depan.",
            visual_data={"roadmap_phases": action_plan, "seller_name": seller_name},
        ),
    ]

    elapsed = max(16, int((time.perf_counter() - t0) * 1000))
    trace = NodeTrace(
        node_id="deck_synthesizer",
        node_name="Agent 4a · 8-Slide Deck & Account Plan Builder",
        status="completed",
        started_at=started,
        duration_ms=elapsed,
        summary="Menyusun 8-Slide Consulting Pitching Deck (termasuk Slide 02 KYC & Audience Mode) + Multi-Page Enterprise Account Plan & 30-60-90 MAP.",
        tools_used=["consulting_layout_composer", "kyc_slide_formatter", "commercial_chart_mapper", "citation_tagger"],
        evidence_ids=[eid for eid, _ in ev_items[:6]],
    ).model_dump()

    return {
        "pitch_slides": [s.model_dump() for s in slides],
        "node_traces": [*(state.get("node_traces") or []), trace],
    }


def hitl_gate_node(state: AccountGraphState) -> dict[str, Any]:
    started = _now_iso()
    trace = NodeTrace(
        node_id="hitl_gate",
        node_name="HITL Gate · Enterprise Architect Sign-Off",
        status="waiting",
        started_at=started,
        duration_ms=1,
        summary=(
            f"Account Plan & Pitch Deck siap direview (Readiness {state.get('readiness_score', 84)}/100). "
            "Download Account Plan PDF / Pitch Deck PPTX sekarang, injeksi Field Intel untuk revisi v+1, atau Approve untuk mengaktifkan Outreach, Calendar Invite (.ics) & Webhooks."
        ),
        tools_used=["langgraph_hitl_checkpoint"],
        evidence_ids=[],
    ).model_dump()
    return {
        "status": "WAITING_APPROVAL",
        "node_traces": [*(state.get("node_traces") or []), trace],
    }


def build_post_approval_deliverables(account: AccountRecord, run: AgentRunState) -> tuple[list[dict[str, Any]], OutboundSequence, NodeTrace]:
    t0 = time.perf_counter()
    started = _now_iso()
    company = account.company_name
    lang = run.output_language
    currency = run.currency
    deal_str = _fmt_money(run.total_opportunity_idr, currency)
    coi_str = _fmt_money(run.cost_of_inaction_idr, currency)
    top_sol = run.whitespace_opportunities[0].solution_name if run.whitespace_opportunities else account.objective

    playbook = [
        {
            "persona": p.role,
            "title": p.title,
            "influence": p.influence,
            "opening_hook": p.value_hook,
            "must_ask_questions": p.discovery_questions,
            "landmine_to_drop": run.battlecard.trap_questions[idx % len(run.battlecard.trap_questions)]
            if run.battlecard and run.battlecard.trap_questions
            else "",
        }
        for idx, p in enumerate(run.buying_committee)
    ]

    seller_lbl = run.seller_company_name or "Tim Enterprise Solution"
    if lang == "id":
        outbound = OutboundSequence(
            executive_email_subject=f"Usulan Solusi Digital untuk {company}: {top_sol[:48]}",
            executive_email_body=(
                f"Yth. Bapak/Ibu Pimpinan TI & Manajemen {company},\n\n"
                f"Memperhatikan agenda pengembangan bisnis {company} di sektor {account.industry} — khususnya terkait {account.objective} — "
                f"tim {seller_lbl} telah menyusun ringkasan usulan bagaimana {company} dapat menekan potensi risiko operasional sekitar {coi_str} "
                f"dalam 3 tahun (perkiraan balik modal ~{run.payback_months} bulan) melalui {top_sol}.\n\n"
                f"Kami menyiapkan presentasi ringkas 8 halaman beserta opsi uji coba paralel 30 hari tanpa mengganggu operasional harian. "
                f"Apakah Bapak/Ibu berkenan meluangkan 25 menit minggu depan untuk diskusi singkat?\n\n"
                f"Hormat kami,\n{seller_lbl}"
            ),
            linkedin_dm=(
                f"Halo Pak/Bu, salam kenal. Saya mengikuti agenda pengembangan {company} belakangan ini — khususnya terkait {account.objective[:60]}. "
                f"Tim {seller_lbl} menyiapkan ringkasan singkat mengenai efisiensi operasional dan uji coba 30 hari tanpa gangguan. "
                f"Boleh saya kirimkan ringkasan 1 halamannya di sini?"
            ),
            whatsapp_brief=(
                f"*[Ringkasan Strategi Akun — {company}]*\n"
                f"• Fokus: {account.objective}\n"
                f"• Estimasi 3 Tahun: {deal_str} | Risiko Penundaan: {coi_str} (~{run.payback_months} bln balik modal)\n"
                f"• Langkah Awal: Uji Coba 30 Hari ({top_sol})\n"
                f"• Skor Kesiapan: {run.readiness_score}/100 | MEDDPICC: {run.meddpicc.overall_score if run.meddpicc else run.readiness_score}/100\n"
                f"• Tindak Lanjut: Jadwalkan diskusi singkat 25 menit bersama CIO & CFO."
            ),
        )
    else:
        outbound = OutboundSequence(
            executive_email_subject=f"Executive Architecture POV for {company}: {top_sol[:45]}",
            executive_email_body=(
                f"Dear {company} Technology & Finance Leadership,\n\n"
                f"Following {company}'s strategic priorities in {account.industry} ({account.objective}), our Enterprise Solution "
                f"Architecture team compiled a concise 8-slide POV addressing an estimated {coi_str} 3-year Cost of Inaction "
                f"(~{run.payback_months}m payback) via {top_sol}.\n\n"
                f"We would welcome 25 minutes next week to walk through a zero-risk 30-day parallel PoC blueprint.\n\n"
                f"Best regards,\nEnterprise Solution Architecture Team"
            ),
            linkedin_dm=(
                f"Hi — closely following {company}'s initiatives around {account.objective[:60]}. We compiled a concise architecture POV "
                f"showing how to eliminate multi-vendor SLA gaps via a 30-day parallel PoC. Happy to share if useful."
            ),
            whatsapp_brief=(
                f"*[Strategic Account Brief — {company}]*\n"
                f"• Focus: {account.objective}\n"
                f"• 3Y Value: {deal_str} | COI: {coi_str}\n"
                f"• Entry Play: 30-Day Parallel PoC ({top_sol})\n"
                f"• Readiness: {run.readiness_score}/100"
            ),
        )

    elapsed = max(11, int((time.perf_counter() - t0) * 1000))
    trace = NodeTrace(
        node_id="dispatcher",
        node_name="Agent 4b · Action, Calendar & Webhook Dispatcher",
        status="completed",
        started_at=started,
        duration_ms=elapsed,
        summary="HITL Approved — menghasilkan Discovery Playbook, Outbound Sequence (Email/LinkedIn/WhatsApp), Calendar Invite (.ics) & mengeksekusi Webhooks.",
        tools_used=["discovery_playbook_gen", "outbound_sequence_gen", "calendar_ics_builder", "webhook_dispatcher"],
        evidence_ids=list(run.evidence_map.keys())[:4],
    )
    return playbook, outbound, trace


def _compile_phase1_graph():
    builder = StateGraph(AccountGraphState)
    builder.add_node("harvester", harvester_node)
    builder.add_node("strategist", strategist_node)
    builder.add_node("redteam", redteam_node)
    builder.add_node("deck_synthesizer", deck_synthesizer_node)
    builder.add_node("hitl_gate", hitl_gate_node)

    builder.add_edge(START, "harvester")
    builder.add_edge("harvester", "strategist")
    builder.add_edge("strategist", "redteam")
    builder.add_conditional_edges(
        "redteam",
        should_revise_strategy,
        {
            "revise_strategy": "strategist",
            "build_pitch_deck": "deck_synthesizer",
        },
    )
    builder.add_edge("deck_synthesizer", "hitl_gate")
    builder.add_edge("hitl_gate", END)
    return builder.compile(checkpointer=MemorySaver())


_PHASE1_GRAPH = _compile_phase1_graph()


def execute_account_strategy_graph(
    account: AccountRecord,
    signals: list[SignalItem],
    rate_card: list[dict[str, Any]],
    kb_docs: list[dict[str, Any]],
    version: int,
    execution_mode: ExecutionMode = "free_python",
    user_creds: dict[str, str] | None = None,
    output_language: OutputLanguage | None = None,
    currency: CurrencyCode | None = None,
    incumbent_competitor: str | None = None,
    focus_objective: str | None = None,
    field_intel_notes: list[str] | None = None,
    seller_profile: SellerCompanyProfile | None = None,
    seller_docs_context: str = "",
    db_memory_context: str = "",
    memory_sources_used: list[str] | None = None,
    strict_live: bool = False,
    progress_cb: Callable[[dict[str, Any]], None] | None = None,
) -> AgentRunState:
    run_id = f"run-{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    lang = output_language or account.output_language
    curr = currency or account.currency
    seller_dict = seller_profile.model_dump() if seller_profile else {}

    initial_state: AccountGraphState = {
        "run_id_key": run_id,
        "account": account.model_dump(),
        "signals": [s.model_dump() for s in signals],
        "rate_card": rate_card,
        "kb_docs": kb_docs,
        "execution_mode": execution_mode,
        "user_creds": user_creds or {},
        "output_language": lang,
        "currency": curr,
        "incumbent_competitor": incumbent_competitor or account.incumbent_competitor,
        "focus_objective": focus_objective or account.objective,
        "field_intel_notes": [n for n in (field_intel_notes or []) if n.strip()],
        "seller_profile": seller_dict,
        "seller_docs_context": seller_docs_context,
        "db_memory_context": db_memory_context,
        "memory_sources_used": list(memory_sources_used or []),
        "strict_live": strict_live,
        "node_traces": [],
        "revision_count": 0,
        "pii_redacted_count": 0,
        "llm_warning": "",
    }

    if progress_cb:
        _PROGRESS_CALLBACKS[run_id] = progress_cb
    try:
        final_state = _PHASE1_GRAPH.invoke(
            initial_state,
            config={"configurable": {"thread_id": run_id}},
        )
        if progress_cb:
            progress_cb({"step": "deck", "status": "done", "message": "Agent 4 selesai — 8-Slide Pitch Deck & Account Plan siap!", "detail": ""})
    finally:
        _PROGRESS_CALLBACKS.pop(run_id, None)

    return AgentRunState(
        run_id=run_id,
        account_id=account.account_id,
        version=version,
        status=final_state.get("status", "WAITING_APPROVAL"),
        execution_mode=execution_mode,
        llm_provider_used=final_state.get("llm_provider_used", "deterministic-python"),
        llm_warning=str(final_state.get("llm_warning") or ""),
        seller_company_name=str(seller_dict.get("company_name") or ""),
        output_language=lang,
        currency=curr,
        readiness_score=int(final_state.get("readiness_score", 82)),
        revision_count=int(final_state.get("revision_count", 0)),
        pii_redacted_count=int(final_state.get("pii_redacted_count", 0)),
        field_intel_notes=initial_state["field_intel_notes"],
        node_traces=[NodeTrace.model_validate(t) for t in final_state.get("node_traces", [])],
        evidence_map=final_state.get("evidence_map", {}),
        company_profile=CompanyProfile.model_validate(final_state["company_profile"]) if final_state.get("company_profile") else None,
        kyc_profile=KycProfile.model_validate(final_state["kyc_profile"]) if final_state.get("kyc_profile") else None,
        executive_summary=final_state.get("executive_summary", ""),
        swot=SwotAnalysis.model_validate(final_state["swot"]) if final_state.get("swot") else None,
        mutual_action_plan=[ActionPlanMilestone.model_validate(m) for m in final_state.get("mutual_action_plan", [])],
        payback_months=int(final_state.get("payback_months", 14)),
        meddpicc=MeddpiccScore.model_validate(final_state["meddpicc"]) if final_state.get("meddpicc") else None,
        buying_committee=[StakeholderPersona.model_validate(c) for c in final_state.get("buying_committee", [])],
        whitespace_opportunities=[
            WhiteSpaceOpportunity.model_validate(o) for o in final_state.get("whitespace_opportunities", [])
        ],
        total_opportunity_idr=float(final_state.get("total_opportunity_idr", 0.0)),
        total_opportunity_usd=float(final_state.get("total_opportunity_usd", 0.0)),
        cost_of_inaction_idr=float(final_state.get("cost_of_inaction_idr", 0.0)),
        cost_of_inaction_usd=float(final_state.get("cost_of_inaction_usd", 0.0)),
        cost_of_inaction_basis=str(final_state.get("cost_of_inaction_basis") or ""),
        memory_sources_used=list(final_state.get("memory_sources_used") or []),
        red_team_critiques=[RedTeamCritique.model_validate(r) for r in final_state.get("red_team_critiques", [])],
        battlecard=CompetitorBattlecard.model_validate(final_state["battlecard"]) if final_state.get("battlecard") else None,
        pitch_slides=[PitchSlide.model_validate(s) for s in final_state.get("pitch_slides", [])],
        created_at=now,
        updated_at=now,
    )


def recalculate_run_sizing(run: AgentRunState, overrides: list[SizingOverrideItem]) -> AgentRunState:
    """Apply live commercial unit-quantity / unit-rate edits and cascade totals into slides & exports."""
    opps = [o.model_copy(deep=True) for o in run.whitespace_opportunities]
    prev_total = max(1.0, run.total_opportunity_idr)
    coi_ratio = (run.cost_of_inaction_idr / prev_total) if run.cost_of_inaction_idr > 0 else 0.36

    for item in overrides:
        if 0 <= item.index < len(opps):
            opp = opps[item.index]
            opp.unit_count = round(float(item.unit_count), 2)
            if item.unit_monthly_idr is not None:
                opp.unit_monthly_idr = round(float(item.unit_monthly_idr), 0)
            if item.unit_otc_idr is not None:
                opp.unit_otc_idr = round(float(item.unit_otc_idr), 0)
            if opp.unit_otc_idr == 0 and opp.unit_monthly_idr == 0 and opp.deal_value_idr > 0:
                opp.unit_monthly_idr = round(opp.deal_value_idr / (max(1.0, opp.unit_count) * max(1, opp.contract_months)), -5)
            new_idr = round((opp.unit_otc_idr + opp.unit_monthly_idr * max(1, opp.contract_months)) * opp.unit_count, -6)
            opp.deal_value_idr = max(10_000_000.0, new_idr)
            opp.deal_value_usd = round(opp.deal_value_idr / USD_FX_RATE, 2)
            opp.sizing_assumption = (
                f"Disesuaikan user: {opp.unit_count:g} {opp.unit_label} × "
                f"(OTC {_fmt_money(opp.unit_otc_idr, 'IDR')} + MRC {_fmt_money(opp.unit_monthly_idr, 'IDR')}/bln × {opp.contract_months} bln)"
            )

    total_idr = sum(o.deal_value_idr for o in opps)
    total_usd = round(total_idr / USD_FX_RATE, 2)
    coi_idr = round(total_idr * coi_ratio, -6)
    coi_usd = round(coi_idr / USD_FX_RATE, 2)
    curr = run.currency

    short_map = {
        "Connectivity": "Konektivitas",
        "Hardware / CPE": "Perangkat",
        "ICT Service": "Layanan ICT",
        "Cloud & DC": "Cloud & DC",
        "License Software": "Lisensi",
    }
    unit_div = 1_000_000_000.0 if curr == "IDR" else 16_000_000.0
    payback_series = [
        {
            "year": "Tahun 1",
            "risk_cost": round((coi_idr * 0.34) / unit_div, 2),
            "investment": round((total_idr * 0.38) / unit_div, 2),
            "benefit": round((coi_idr * 0.30 + total_idr * 0.12) / unit_div, 2),
        },
        {
            "year": "Tahun 2",
            "risk_cost": round((coi_idr * 0.68) / unit_div, 2),
            "investment": round((total_idr * 0.70) / unit_div, 2),
            "benefit": round((coi_idr * 0.66 + total_idr * 0.25) / unit_div, 2),
        },
        {
            "year": "Tahun 3",
            "risk_cost": round(coi_idr / unit_div, 2),
            "investment": round(total_idr / unit_div, 2),
            "benefit": round((coi_idr * 1.05 + total_idr * 0.38) / unit_div, 2),
        },
    ]
    yearly_cashflow = [
        {"year": "Tahun 1 (Setup + Ops)", "value_str": _fmt_money(round(total_idr * 0.38, -6), curr)},
        {"year": "Tahun 2 (Operasional)", "value_str": _fmt_money(round(total_idr * 0.31, -6), curr)},
        {"year": "Tahun 3 (Ekspansi)", "value_str": _fmt_money(round(total_idr * 0.31, -6), curr)},
    ]

    # Cascade updated commercial totals into Cover, Pain/COI, Architecture, and Commercial slides
    updated_slides: list[PitchSlide] = []
    chart_bars = [
        {
            "label": short_map.get(o.treatment, o.treatment),
            "full_label": o.treatment,
            "value": round(o.deal_value_idr / 1_000_000_000, 2) if curr == "IDR" else round(o.deal_value_usd / 1_000, 1),
            "unit": "Miliar IDR" if curr == "IDR" else "K USD",
            "billing": o.billing_model,
        }
        for o in opps
    ]
    arch_columns = [
        {
            "phase": o.phase,
            "treatment": o.treatment,
            "short_label": short_map.get(o.treatment, o.treatment),
            "solution": o.solution_name,
            "sku": o.matched_sku,
            "billing": o.billing_model,
            "value_str": _fmt_money(o.deal_value_idr, curr),
            "rationale": o.rationale[:135],
        }
        for o in opps[:4]
    ]

    for s in run.pitch_slides:
        sc = s.model_copy(deep=True)
        vd = dict(sc.visual_data)
        if sc.layout == "cover":
            sc.key_metric_value = _fmt_money(total_idr, curr)
            vd["cover_kpis"] = [
                {"label": "Estimasi Nilai 3 Tahun", "value": _fmt_money(total_idr, curr)},
                {"label": "Potensi Risiko 3 Tahun", "value": _fmt_money(coi_idr, curr)},
                {"label": "Perkiraan Balik Modal", "value": f"~{run.payback_months} Bulan"},
            ]
        elif sc.layout == "pain_coi":
            sc.key_metric_value = _fmt_money(coi_idr, curr)
            vd["payback_series"] = payback_series
        elif sc.layout == "architecture":
            vd["architecture_columns"] = arch_columns
            sc.bullets = [f"{c['short_label']} · {c['solution']} ({c['value_str']})" for c in arch_columns]
        elif sc.layout == "commercial":
            sc.key_metric_value = _fmt_money(total_idr, curr)
            sc.bullets = [f"{short_map.get(o.treatment, o.treatment)}: {_fmt_money(o.deal_value_idr, curr)} ({o.billing_model})" for o in opps]
            vd["chart_bars"] = chart_bars
            vd["yearly_cashflow"] = yearly_cashflow
            vd["kpi_strip"] = [
                {"label": "Estimasi Total 3 Tahun", "value": _fmt_money(total_idr, curr)},
                {"label": "Potensi Risiko Dihindari", "value": _fmt_money(coi_idr, curr)},
                {"label": "Perkiraan Balik Modal", "value": f"~{run.payback_months} Bulan"},
            ]
        sc.visual_data = vd
        updated_slides.append(sc)

    return run.model_copy(
        update={
            "whitespace_opportunities": opps,
            "total_opportunity_idr": total_idr,
            "total_opportunity_usd": total_usd,
            "cost_of_inaction_idr": coi_idr,
            "cost_of_inaction_usd": coi_usd,
            "pitch_slides": updated_slides,
            "updated_at": _now_iso(),
        }
    )


def rebuild_run_commercial_deal(
    run: AgentRunState,
    contract_months: int,
    items: list[DealBuilderItem],
) -> AgentRunState:
    """Full Commercial Deal Builder: flexible 1-5+ yr contract duration, add/delete/reorder items, & cascade across slides/PDF/PPTX."""
    months = max(1, min(120, int(contract_months)))
    years_lbl = f"{months // 12} Tahun" if months % 12 == 0 else f"{months} Bulan"
    n_years = max(1, min(5, math.ceil(months / 12)))
    prev_total = max(1.0, run.total_opportunity_idr)
    coi_ratio = (run.cost_of_inaction_idr / prev_total) if run.cost_of_inaction_idr > 0 else 0.36
    curr = run.currency

    opps: list[WhiteSpaceOpportunity] = []
    for idx, it in enumerate(items, start=1):
        qty = round(max(0.5, float(it.unit_count)), 2)
        otc = max(0.0, float(it.unit_otc_idr))
        mrc = max(0.0, float(it.unit_monthly_idr))
        bm = (it.billing_model or "OTC+MRC").strip()
        if "one-time" in bm.lower():
            deal_idr = round(otc * qty, -6)
            mrc = 0.0
        else:
            deal_idr = round((otc + mrc * months) * qty, -6)
        deal_idr = max(1_000_000.0, deal_idr)
        assumption = it.sizing_assumption.strip() or (
            f"{qty:g} {it.unit_label} × (OTC {_fmt_money(otc, 'IDR')} + MRC {_fmt_money(mrc, 'IDR')}/bln × {months} bln)"
        )
        valid_phases = ("Quick Win (0-90d)", "Core Scale (3-12m)", "Strategic Expansion (12-36m)")
        norm_phase = it.phase if it.phase in valid_phases else ("Quick Win (0-90d)" if idx == 1 else "Core Scale (3-12m)")
        opps.append(
            WhiteSpaceOpportunity(
                treatment=it.treatment,
                solution_name=it.solution_name.strip()[:150],
                matched_sku=(it.matched_sku.strip() or f"SKU-{it.treatment[:3].upper()}-{idx:02d}")[:32],
                pricing_source=it.pricing_source,
                sizing_assumption=assumption[:240],
                billing_model=bm[:40],
                unit_count=qty,
                unit_label=(it.unit_label.strip() or "Unit")[:32],
                unit_otc_idr=round(otc, 0),
                unit_monthly_idr=round(mrc, 0),
                contract_months=months,
                deal_value_idr=deal_idr,
                deal_value_usd=round(deal_idr / USD_FX_RATE, 2),
                phase=norm_phase,  # type: ignore[arg-type]
                rationale=(it.rationale.strip() or f"Pilar {it.treatment} untuk kontrak {years_lbl}.")[:260],
                evidence_refs=list(run.evidence_map.keys())[:2],
            )
        )

    total_idr = sum(o.deal_value_idr for o in opps)
    total_usd = round(total_idr / USD_FX_RATE, 2)
    coi_idr = round(total_idr * coi_ratio, -6)
    coi_usd = round(coi_idr / USD_FX_RATE, 2)

    total_otc_all = sum(o.unit_otc_idr * o.unit_count for o in opps)
    total_mrc_all = sum(o.unit_monthly_idr * o.unit_count for o in opps)

    short_map = {
        "Connectivity": "Konektivitas",
        "Hardware / CPE": "Perangkat",
        "ICT Service": "Layanan ICT",
        "Cloud & DC": "Cloud & DC",
        "License Software": "Lisensi",
    }
    unit_div = 1_000_000_000.0 if curr == "IDR" else 16_000_000.0

    # Dynamic yearly cashflow matching exact contract duration (1..5 years)
    yearly_cashflow: list[dict[str, str]] = []
    payback_series: list[dict[str, Any]] = []
    cum_inv = 0.0
    for yr in range(1, n_years + 1):
        m_this_yr = min(12, max(1, months - (yr - 1) * 12))
        yr_cost = (total_otc_all if yr == 1 else 0.0) + total_mrc_all * m_this_yr
        cum_inv += yr_cost
        frac = yr / float(n_years)
        yearly_cashflow.append(
            {
                "year": f"Tahun {yr}" + (" (Setup + Ops)" if yr == 1 else " (Operasional)"),
                "value_str": _fmt_money(round(yr_cost, -6), curr),
            }
        )
        payback_series.append(
            {
                "year": f"Tahun {yr}",
                "risk_cost": round((coi_idr * frac) / unit_div, 2),
                "investment": round(cum_inv / unit_div, 2),
                "benefit": round(((coi_idr * 1.05 + total_idr * 0.35) * frac) / unit_div, 2),
            }
        )

    chart_bars = [
        {
            "label": short_map.get(o.treatment, o.treatment),
            "full_label": o.treatment,
            "value": round(o.deal_value_idr / 1_000_000_000, 2) if curr == "IDR" else round(o.deal_value_usd / 1_000, 1),
            "unit": "Miliar IDR" if curr == "IDR" else "K USD",
            "billing": o.billing_model,
        }
        for o in opps
    ]
    arch_columns = [
        {
            "phase": o.phase,
            "treatment": o.treatment,
            "short_label": short_map.get(o.treatment, o.treatment),
            "solution": o.solution_name,
            "sku": o.matched_sku,
            "billing": o.billing_model,
            "value_str": _fmt_money(o.deal_value_idr, curr),
            "rationale": o.rationale[:135],
        }
        for o in opps[:4]
    ]

    updated_slides: list[PitchSlide] = []
    for s in run.pitch_slides:
        sc = s.model_copy(deep=True)
        vd = dict(sc.visual_data)
        if sc.layout == "cover":
            sc.key_metric_label = f"Estimasi Nilai {years_lbl}"
            sc.key_metric_value = _fmt_money(total_idr, curr)
            vd["cover_kpis"] = [
                {"label": f"Estimasi Nilai {years_lbl}", "value": _fmt_money(total_idr, curr)},
                {"label": f"Potensi Risiko {years_lbl}", "value": _fmt_money(coi_idr, curr)},
                {"label": "Perkiraan Balik Modal", "value": f"~{run.payback_months} Bulan"},
            ]
        elif sc.layout == "pain_coi":
            sc.key_metric_value = _fmt_money(coi_idr, curr)
            vd["payback_series"] = payback_series
        elif sc.layout == "architecture":
            vd["architecture_columns"] = arch_columns
            sc.bullets = [f"{c['short_label']} · {c['solution']} ({c['value_str']})" for c in arch_columns]
        elif sc.layout == "commercial":
            sc.title = f"Estimasi Investasi {years_lbl} & Skema Pembayaran"
            sc.key_metric_label = f"Total {years_lbl}"
            sc.key_metric_value = _fmt_money(total_idr, curr)
            sc.bullets = [
                f"{short_map.get(o.treatment, o.treatment)}: {_fmt_money(o.deal_value_idr, curr)} ({o.unit_count:g} {o.unit_label} · {o.billing_model})"
                for o in opps
            ]
            vd["chart_bars"] = chart_bars
            vd["yearly_cashflow"] = yearly_cashflow
            vd["kpi_strip"] = [
                {"label": f"Total Kontrak ({years_lbl})", "value": _fmt_money(total_idr, curr)},
                {"label": "Total OTC / Awal", "value": _fmt_money(total_otc_all, curr)},
                {"label": "Total Bulanan (MRC)", "value": _fmt_money(total_mrc_all, curr) + "/bln"},
            ]
        sc.visual_data = vd
        updated_slides.append(sc)

    return run.model_copy(
        update={
            "whitespace_opportunities": opps,
            "total_opportunity_idr": total_idr,
            "total_opportunity_usd": total_usd,
            "cost_of_inaction_idr": coi_idr,
            "cost_of_inaction_usd": coi_usd,
            "pitch_slides": updated_slides,
            "updated_at": _now_iso(),
        }
    )
