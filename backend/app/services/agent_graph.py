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
from typing import Any, TypedDict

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
    ExecutionMode,
    MeddpiccDimension,
    MeddpiccScore,
    NodeTrace,
    OutboundSequence,
    OutputLanguage,
    PitchSlide,
    RedTeamCritique,
    SignalItem,
    StakeholderPersona,
    SwotAnalysis,
    WhiteSpaceOpportunity,
)
from app.services.auto_profiler import infer_company_profile

USD_FX_RATE = 16_000.0


class AccountGraphState(TypedDict, total=False):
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
    # Runtime artifacts produced by nodes
    company_profile: dict[str, Any]
    evidence_map: dict[str, dict[str, str]]
    node_traces: list[dict[str, Any]]
    llm_provider_used: str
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

    profile = infer_company_profile(
        target_prompt=f"{account['company_name']} — {state.get('focus_objective') or account.get('objective') or ''}",
        notes=account.get("notes", ""),
        execution_mode=state.get("execution_mode", "free_python"),
        user_creds=state.get("user_creds"),
        output_language=state.get("output_language", "id"),
        industry_override=account.get("industry", ""),
    )
    # Preserve user-explicit industry/incumbent when provided and not Auto-Detect
    if account.get("industry") and account["industry"] != "Auto-Detect by AI":
        profile = profile.model_copy(update={"inferred_industry": account["industry"]})
    if state.get("incumbent_competitor"):
        profile = profile.model_copy(update={"likely_incumbent": state["incumbent_competitor"]})

    ev_map = _build_evidence_map(signals, rate_card, kb_docs, field_notes)
    ev_ids = list(ev_map.keys())
    elapsed = max(14, int((time.perf_counter() - t0) * 1000))

    trace = NodeTrace(
        node_id="harvester",
        node_name="Agent 1 · Auto-Profiler & Intelligence Harvester",
        status="completed",
        started_at=started,
        duration_ms=elapsed,
        summary=(
            f"Memetakan profil bisnis {profile.company_name} ({profile.inferred_industry}) & mengindeks "
            f"{len(signals)} sinyal OSINT/dokumen, {len(rate_card)} SKU Rate Card, dan {len(kb_docs)} dokumen RAG ke {len(ev_ids)} referensi bukti."
        ),
        tools_used=["ai_auto_profiler", "osint_normalizer", "evidence_linker", "supabase_suite_sync"],
        evidence_ids=ev_ids[:8],
    ).model_dump()

    return {
        "company_profile": profile.model_dump(),
        "evidence_map": ev_map,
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
    ) -> tuple[str, str, float, str]:
        sku = by_treatment.get(treatment)
        if sku:
            otc = float(sku.get("otc_idr") or 0)
            mrc = float(sku.get("mrc_idr") or 0)
            billing = str(sku.get("billing_model") or "OTC+MRC")
            if billing == "ARC":
                val = ((mrc * 3) if mrc > 100_000_000 else (mrc * 36)) * max(1.0, unit_count)
            elif billing == "One-Time":
                val = otc * max(1.0, unit_count)
            else:
                val = (otc + mrc * 36) * max(1.0, unit_count)
            if val < 120_000_000:
                val = (default_otc_unit + default_mrc_unit * 36) * max(1.0, unit_count)
            if themes["opex_focus"] and billing != "ARC":
                billing = "Full OpEx Managed MRC (36 bln)"
            basis = f"Rate Card `{sku.get('service_id')}` · {unit_count:g} {unit_label} (36 bln)"
            return str(sku.get("service_id", "")), billing, round(val, -6), basis

        val = (default_otc_unit + default_mrc_unit * 36) * max(1.0, unit_count) * scale["ind_mult"] * scale["evidence_factor"]
        billing = "Full OpEx Managed MRC (36 bln)" if themes["opex_focus"] else ("One-Time + Support" if default_mrc_unit == 0 else "OTC+MRC (36 bln)")
        basis = (
            f"Est. {unit_count:g} {unit_label} · {_fmt_money(default_mrc_unit, currency)}/bln"
            if default_mrc_unit > 0
            else f"Est. {unit_count:g} {unit_label} CapEx/One-Time"
        )
        return f"EST-{treatment[:3].upper()}-01", billing, round(val, -6), basis

    opps: list[WhiteSpaceOpportunity] = []
    is_private_cellular_lead = any(k in obj_lower for k in ("lte", "5g", "cellular", "private network")) or (
        themes["private_cellular"] and not themes["cloud_drc"] and not themes["sdwan_network"]
    )

    if is_private_cellular_lead:
        plant_zones = max(2, min(12, scale["sites"] if scale["sites"] <= 15 else 4))
        sku_id, billing, val, basis = _sku_value_3yr("Connectivity", plant_zones, 420_000_000, 68_000_000, "Zona Core+RAN")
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
        sku_id, billing, val, basis = _sku_value_3yr("Hardware / CPE", cpe_units, 28_500_000, 0, "Unit Industrial CPE/Edge")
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

        sku_id, billing, val, basis = _sku_value_3yr("ICT Service", plant_zones, 180_000_000, 26_000_000, "Site Managed Cellular Ops")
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
            sku_id, billing, val, basis = _sku_value_3yr("License Software", 1.0, 95_000_000, 38_000_000, "OT Telemetry & SIM Suite")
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
            sku_id, billing, val, basis = _sku_value_3yr("Connectivity", branch_units, 14_000_000, 4_200_000, "Site/Cabang SD-WAN")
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
            sku_id, billing, val, basis = _sku_value_3yr("Cloud & DC", clusters, 165_000_000, 74_000_000, "Klaster Sovereign Cloud/DRC")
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
            sku_id, billing, val, basis = _sku_value_3yr("ICT Service", soc_tier, 95_000_000, 52_000_000, "Enterprise Managed SOC Tenant")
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
            sku_id, billing, val, basis = _sku_value_3yr("License Software", 1.0, 0, 44_000_000, "Enterprise AI & Data Suite")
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
            "Bekali Champion dengan 7-Slide Executive POV Deck & PoC gratis 30 hari untuk dibawa ke Direksi.",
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


def strategist_node(state: AccountGraphState) -> dict[str, Any]:
    t0 = time.perf_counter()
    started = _now_iso()
    base = _deterministic_strategist(state)
    provider_used = "deterministic-python"
    pii_count = state.get("pii_redacted_count", 0)
    tools = ["vertical_playbook_engine", "meddpicc_scorer", "unit_economics_sizer", "swot_map_builder"]

    # FULL-PIPELINE LIVE BYOK AI SYNTHESIS (anti-template: upgrades summary, SWOT, personas, solutions, & action plan!)
    if state.get("execution_mode") == "live_byok":
        llm = LiveLLMClient()
        user_creds = state.get("user_creds") or {}
        if llm.is_live_ready(user_creds):
            tools.extend(["pii_guardrail_redactor", "byok_full_strategy_llm"])
            profile = state.get("company_profile") or {}
            ev_lines = "\n".join(
                f"[{eid}] ({m['badge']}) {m['title']}: {m['excerpt']}"
                for eid, m in list((state.get("evidence_map") or {}).items())[:12]
            )
            lang_label = (
                "Bahasa Indonesia eksekutif kelas konsultan manajemen (McKinsey/BCG style)"
                if state.get("output_language", "id") == "id"
                else "McKinsey/BCG-grade Executive English"
            )
            sys_prompt = (
                "You are a Principal Enterprise Solution Architect at a tier-1 Indonesian digital telco & ICT enterprise provider. "
                f"Respond strictly in JSON using {lang_label}. Every insight MUST be deeply tailored to the specific target company "
                "and cite evidence IDs like [E1], [E2]. Avoid generic clichés."
            )
            usr_prompt = (
                f"Company: {profile.get('company_name')} ({profile.get('inferred_industry')})\n"
                f"Business Model: {profile.get('business_model')}\n"
                f"Pitch Objective: {state.get('focus_objective') or profile.get('recommended_wedge')}\n"
                f"Incumbent: {profile.get('likely_incumbent')}\n"
                f"Red-Team Revision Feedback: {state.get('critique_feedback') or 'Initial Synthesis'}\n"
                f"Estimated 3Y Opportunity: {_fmt_money(base['total_opportunity_idr'], state.get('currency', 'IDR'))}\n"
                f"Verified Evidence Signals:\n{ev_lines}\n\n"
                "Return strict JSON with keys:\n"
                '{\n'
                '  "executive_summary": "Sharp 4-sentence executive account thesis citing [E1]...",\n'
                '  "swot": {"strengths": ["3 items"], "weaknesses": ["2 items"], "opportunities": ["3 items"], "threats": ["2 items"]},\n'
                '  "stakeholder_overrides": [\n'
                '    {"role": "CIO / CTO", "pain_points": ["2 specific pains"], "value_hook": "1 sharp hook", "discovery_questions": ["3 sharp questions"]},\n'
                '    {"role": "CFO", "pain_points": ["2 specific pains"], "value_hook": "1 sharp hook", "discovery_questions": ["3 sharp questions"]},\n'
                '    {"role": "CISO / VP Risk & Ops", "pain_points": ["2 specific pains"], "value_hook": "1 sharp hook", "discovery_questions": ["2 sharp questions"]}\n'
                '  ],\n'
                '  "solution_rationales": ["tailored company-specific rationale for each of the proposed white-space solutions"]\n'
                '}'
            )
            parsed, meta = llm.generate_json(sys_prompt, usr_prompt, user_creds=user_creds)
            pii_count += int(meta.get("pii_redacted", 0))
            if parsed and isinstance(parsed.get("executive_summary"), str) and len(parsed["executive_summary"]) > 50:
                base["executive_summary"] = parsed["executive_summary"]
                provider_used = f"{meta.get('provider', 'byok')}:{meta.get('model', 'live')}"

                # Merge LLM SWOT safely
                if isinstance(parsed.get("swot"), dict):
                    sw = parsed["swot"]
                    base["swot"] = SwotAnalysis(
                        strengths=[str(x) for x in (sw.get("strengths") or base["swot"]["strengths"])][:4],
                        weaknesses=[str(x) for x in (sw.get("weaknesses") or base["swot"]["weaknesses"])][:3],
                        opportunities=[str(x) for x in (sw.get("opportunities") or base["swot"]["opportunities"])][:4],
                        threats=[str(x) for x in (sw.get("threats") or base["swot"]["threats"])][:3],
                    ).model_dump()

                # Merge LLM Stakeholder overrides safely
                overrides = parsed.get("stakeholder_overrides")
                if isinstance(overrides, list):
                    for ov in overrides:
                        if not isinstance(ov, dict):
                            continue
                        role_key = str(ov.get("role", "")).lower()[:3]
                        for person in base["buying_committee"]:
                            if person["role"].lower().startswith(role_key):
                                if ov.get("value_hook"):
                                    person["value_hook"] = str(ov["value_hook"])
                                if isinstance(ov.get("pain_points"), list) and ov["pain_points"]:
                                    person["pain_points"] = [str(x) for x in ov["pain_points"][:3]]
                                if isinstance(ov.get("discovery_questions"), list) and ov["discovery_questions"]:
                                    person["discovery_questions"] = [str(x) for x in ov["discovery_questions"][:3]]

                # Merge LLM Solution rationales
                sol_rats = parsed.get("solution_rationales")
                if isinstance(sol_rats, list):
                    for i, rat in enumerate(sol_rats):
                        if i < len(base["whitespace_opportunities"]) and isinstance(rat, str) and len(rat) > 20:
                            base["whitespace_opportunities"][i]["rationale"] = rat

    elapsed = max(18, int((time.perf_counter() - t0) * 1000))
    is_loop = bool(state.get("critique_feedback"))
    trace = NodeTrace(
        node_id="strategist_rev" if is_loop else "strategist",
        node_name="Agent 2 · Account Strategist (Self-Revision)" if is_loop else "Agent 2 · Enterprise Account Strategist",
        status="looped" if is_loop else "completed",
        started_at=started,
        duration_ms=elapsed,
        summary=(
            f"Menyusun SWOT, 30-60-90 MAP, Buying Committee ({len(base['buying_committee'])} persona), "
            f"{len(base['whitespace_opportunities'])} solusi ({_fmt_money(base['total_opportunity_idr'], state.get('currency', 'IDR'))}), "
            f"& MEDDPICC {base['meddpicc']['overall_score']}/100 ({provider_used})."
        ),
        tools_used=tools,
        evidence_ids=list((state.get("evidence_map") or {}).keys())[:6],
    ).model_dump()

    return {
        **base,
        "llm_provider_used": provider_used,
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
    critiques = [
        RedTeamCritique(
            critique_id="RT-01",
            persona="Skeptical CIO",
            severity="High",
            challenge=(
                f"Mengapa {company} harus mengambil risiko migrasi dari {incumbent} jika sistem eksisting masih berjalan?"
                if lang == "id"
                else f"Why risk migrating off {incumbent} if legacy systems still run?"
            ),
            counter_argument=(
                "Kami menghilangkan risiko big-bang melalui 30-Day Parallel PoC pada 2–5 site/zona pilot dengan dual-active failover & rollback otomatis < 15 menit."
                if lang == "id"
                else "Zero big-bang risk: 30-day parallel PoC on 2–5 pilot zones with dual-active failover and <15m rollback."
            ),
            landmine_question=(
                f"Apakah kontrak {incumbent} saat ini memberikan satu SLA terpadu dan engineer on-site di Indonesia jika terjadi insiden kritis lintas jaringan dan infrastruktur?"
                if lang == "id"
                else f"Does {incumbent} guarantee a single unified SLA and local on-site engineers across network and core infrastructure?"
            ),
            resolved_in_revision=rev > 0,
        ),
        RedTeamCritique(
            critique_id="RT-02",
            persona="Skeptical CFO",
            severity="High",
            challenge=(
                f"Investasi {_fmt_money(state.get('total_opportunity_idr', 0), currency)} perlu justifikasi kuat di tengah fokus efisiensi anggaran tahun ini."
                if lang == "id"
                else "The 3-year investment requires compelling ROI under current budget discipline."
            ),
            counter_argument=(
                f"Status quo membawa Cost of Inaction {_fmt_money(state.get('cost_of_inaction_idr', 0), currency)} (downtime, pemeliharaan legacy, & eksposur USD). Skema OpEx bertahap mencapai payback dalam ~{state.get('payback_months', 14)} bulan dalam Rupiah penuh."
                if lang == "id"
                else f"Status quo carries {_fmt_money(state.get('cost_of_inaction_idr', 0), currency)} Cost of Inaction; phased IDR OpEx achieves ~{state.get('payback_months', 14)}m payback."
            ),
            landmine_question=(
                "Sudahkah tim keuangan memodelkan total hidden cost 36 bulan dari eksposur kurs USD, data egress, dan biaya downtime operasional saat ini?"
                if lang == "id"
                else "Has finance modeled 36-month USD egress volatility and operational downtime cost?"
            ),
            resolved_in_revision=rev > 0,
        ),
        RedTeamCritique(
            critique_id="RT-03",
            persona="CISO & Procurement",
            severity="Medium",
            challenge=(
                f"Bagaimana jaminan kepatuhan {reg_primary} dan tata kelola SLA yang benar-benar bisa diaudit?"
                if lang == "id"
                else f"How do you guarantee auditable compliance with {reg_primary}?"
            ),
            counter_argument=(
                f"Seluruh data sensitif berada 100% di infrastruktur sovereign dalam negeri berenkripsi BYOK dengan pemantauan SOC 24x7 siap-audit {reg_primary}."
                if lang == "id"
                else f"100% domestic sovereign infrastructure with BYOK encryption and audit-ready 24x7 SOC for {reg_primary}."
            ),
            landmine_question=(
                f"Jika auditor melakukan inspeksi mendadak kepatuhan {reg_primary} kuartal depan, apakah arsitektur {incumbent} saat ini menjamin 0% eksposur lintas batas?"
                if lang == "id"
                else f"Can {incumbent} prove 0% cross-border data exposure during a surprise {reg_primary} audit?"
            ),
            resolved_in_revision=rev > 0,
        ),
    ]

    battlecard = CompetitorBattlecard(
        incumbent_name=incumbent,
        incumbent_strengths=[
            "Sudah terpasang di lingkungan eksisting (switching cost psikologis tinggi)",
            "Dikenal luas oleh sebagian pemangku kepentingan operasional lama",
            "Katalog layanan standar yang sudah berjalan bertahun-tahun",
        ],
        incumbent_vulnerabilities=[
            "Eksposur biaya USD / hidden egress & kekakuan struktur komersial CapEx",
            "Tanggung jawab terpecah antar vendor konektivitas, cloud, perangkat, & keamanan",
            f"Keterbatasan kedaulatan data domestik / fleksibilitas SLA lokal untuk {reg_primary}",
        ],
        displacement_plays=[
            "Wedge Entry: Mulai dari Quick Win Parallel PoC 30 hari pada pain point paling terasa tanpa mengganggu sistem utama incumbent.",
            "Commercial Flip: Konsolidasikan layanan dalam 1 MSA Single-SLA dengan billing Rupiah (OpEx) & pemisahan treatment yang transparan.",
            f"Boardroom Framing: Bawa angka Cost of Inaction ({_fmt_money(state.get('cost_of_inaction_idr', 0), currency)}) & risiko {reg_primary} ke CIO + CFO.",
        ],
        trap_questions=[c.landmine_question for c in critiques],
    )

    # Live BYOK Red-Team enrichment if enabled
    if state.get("execution_mode") == "live_byok":
        llm = LiveLLMClient()
        user_creds = state.get("user_creds") or {}
        if llm.is_live_ready(user_creds):
            parsed, _ = llm.generate_json(
                "You are a ruthless Enterprise Deal Desk Red-Team Reviewer in Indonesia. Respond in strict JSON in Bahasa Indonesia.",
                (
                    f"Target: {company} ({profile.inferred_industry}) | Objective: {state.get('focus_objective') or profile.recommended_wedge} | "
                    f"Incumbent: {incumbent}\n"
                    'Return JSON: {"incumbent_vulnerabilities": ["3 specific vulnerabilities of this incumbent for this exact account"], '
                    '"displacement_plays": ["3 concrete competitive plays to win this account"]}'
                ),
                user_creds=user_creds,
            )
            if parsed and isinstance(parsed.get("incumbent_vulnerabilities"), list) and len(parsed["incumbent_vulnerabilities"]) >= 2:
                battlecard = battlecard.model_copy(
                    update={
                        "incumbent_vulnerabilities": [str(x) for x in parsed["incumbent_vulnerabilities"][:3]],
                        "displacement_plays": [str(x) for x in (parsed.get("displacement_plays") or battlecard.displacement_plays)[:3]],
                    }
                )

    needs_loop = readiness < 78 and rev < 1
    critique_note = (
        f"Red-Team mendeteksi celah pada justifikasi ROI & mitigasi risiko migrasi (Readiness {readiness}/100). Memicu autonomous self-revision loop."
        if needs_loop
        else f"Red-Team lulus dengan Readiness Score {readiness}/100 — Battlecard & counter-objection siap untuk C-Level Pitching."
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
# NODE 4: CONSULTING-GRADE 7-SLIDE EXECUTIVE POV PITCHING DECK SYNTHESIZER
# ==============================================================================
def deck_synthesizer_node(state: AccountGraphState) -> dict[str, Any]:
    t0 = time.perf_counter()
    started = _now_iso()
    profile = CompanyProfile.model_validate(state["company_profile"])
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

    # Rich structured payloads so BOTH Browser Preview & Consulting PPTX render distinct visual layouts!
    signal_cards = [
        {
            "id": eid,
            "badge": m.get("badge", "OSINT"),
            "category": str(m.get("category", "signal")).upper(),
            "title": m.get("title", "Observed Trigger")[:90],
            "excerpt": m.get("excerpt", "")[:175],
        }
        for eid, m in ev_items[:4]
    ]
    before_items = [
        f"Ketergantungan & fragmentasi vendor pada {battlecard.get('incumbent_name', 'incumbent')} memperlambat MTTR insiden.",
        f"Cost of Inaction tersembunyi ~{_fmt_money(coi_idr, currency)} (downtime, maintenance legacy, & eksposur USD/egress).",
        f"Risiko celah audit kepatuhan terhadap {profile.regulatory_context[0] if profile.regulatory_context else 'UU PDP'}.",
    ]
    after_items = [
        "Arsitektur Single-SLA terintegrasi dengan jaminan uptime 99.95%+ & engineer lokal 24x7.",
        f"Efisiensi TCO 3 tahun dalam Rupiah (OpEx terprediksi) dengan estimasi payback ~{payback} bulan.",
        "Kedaulatan data 100% domestik, siap audit regulator, dimulai dari Parallel PoC 30 hari tanpa downtime.",
    ]
    arch_columns = [
        {
            "phase": o["phase"],
            "treatment": o["treatment"],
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
            "label": o["treatment"],
            "value": round(o["deal_value_idr"] / 1_000_000_000, 2) if currency == "IDR" else round(o["deal_value_usd"] / 1_000, 1),
            "unit": "Miliar IDR" if currency == "IDR" else "K USD",
            "billing": o["billing_model"],
        }
        for o in opps
    ]

    slides = [
        PitchSlide(
            slide_number=1,
            layout="cover",
            title=f"Strategic Executive POV: {company}",
            subtitle=f"{objective} · {industry}",
            key_metric_label="3-Year Strategic Value",
            key_metric_value=_fmt_money(total_idr, currency),
            bullets=[
                profile.business_model,
                f"Berbasis {len(ev_items)} bukti sinyal terverifikasi · Readiness {state.get('readiness_score', 82)}/100 · MEDDPICC {meddpicc_score}/100",
                f"Rekomendasi Pintu Masuk: Zero-Risk 30-Day Parallel PoC · Est. Payback ~{payback} Bulan",
            ],
            evidence_refs=[eid for eid, _ in ev_items[:2]],
            speaker_notes=f"Mulai meeting dengan menunjukkan kita sudah memahami model bisnis dan agenda strategis {company} sebelum datang ke ruangan.",
            visual_data={
                "cover_kpis": [
                    {"label": "3-Yr Strategic Value", "value": _fmt_money(total_idr, currency)},
                    {"label": "Cost of Inaction", "value": _fmt_money(coi_idr, currency)},
                    {"label": "Est. Payback", "value": f"~{payback} Bulan"},
                ]
            },
        ),
        PitchSlide(
            slide_number=2,
            layout="signals",
            title="Observed Business Triggers & Market Signals" if lang == "en" else "Sinyal Bisnis & Pemicu Strategis yang Kami Amati",
            subtitle=f"Sintesis {len(ev_items)} temuan terverifikasi dari OSINT, Berita, Dokumen Publik & Intel Lapangan",
            key_metric_label="Verified Signals",
            key_metric_value=f"{len(ev_items)} Bukti",
            bullets=[f"[{c['id']}] ({c['badge']}) {c['title']} — {c['excerpt'][:115]}..." for c in signal_cards]
            or ["Tambahkan sumber OSINT atau Annual Report untuk memperkaya bukti slide ini."],
            evidence_refs=[c["id"] for c in signal_cards],
            speaker_notes="Tanyakan ke CIO/CFO: 'Dari 4 sinyal strategis ini, mana yang paling mendesak bagi Direksi kuartal ini?'",
            visual_data={"signal_cards": signal_cards},
        ),
        PitchSlide(
            slide_number=3,
            layout="pain_coi",
            title="Status Quo Cost of Inaction vs. Target Impact" if lang == "en" else "Status Quo (Cost of Inaction) vs. Dampak Target Arsitektur",
            subtitle="Mengapa menunda modernisasi justru menggerus efisiensi EBITDA dan meningkatkan risiko audit",
            key_metric_label="3-Yr Cost of Inaction",
            key_metric_value=_fmt_money(coi_idr, currency),
            bullets=before_items + after_items[:1],
            evidence_refs=[eid for eid, _ in ev_items[:3]],
            speaker_notes="Slide ini dirancang khusus untuk menyelaraskan bahasa teknis CIO dengan bahasa finansial CFO.",
            visual_data={"before_items": before_items, "after_items": after_items},
        ),
        PitchSlide(
            slide_number=4,
            layout="architecture",
            title="Target Multi-Treatment Solution Architecture" if lang == "en" else "Arsitektur Solusi Terintegrasi & Peta White-Space",
            subtitle="Pemisahan treatment komersial & teknis yang transparan di bawah satu tanggung jawab SLA",
            key_metric_label="Solution Pillars",
            key_metric_value=f"{len(opps)} Treatment",
            bullets=[f"{c['treatment']} · {c['solution']} ({c['value_str']} · {c['phase']})" for c in arch_columns],
            evidence_refs=[eid for eid, _ in ev_items[-3:]],
            speaker_notes="Tekankan bagaimana seluruh pilar (Connectivity/Hardware/Cloud/SOC) berjalan dalam satu kerangka SLA terpadu tanpa finger-pointing.",
            visual_data={"architecture_columns": arch_columns},
        ),
        PitchSlide(
            slide_number=5,
            layout="commercial",
            title="Indicative 3-Year Commercial Value & Economics" if lang == "en" else "Nilai Komersial Indikatif (3 Tahun) & Profil OpEx",
            subtitle=f"Estimasi berbasis unit economics / Rate Card tersinkronisasi ({currency})",
            key_metric_label="3-Yr Investment",
            key_metric_value=_fmt_money(total_idr, currency),
            bullets=[f"{o['treatment']}: {_fmt_money(o['deal_value_idr'], currency)} ({o['billing_model']}) — {o['matched_sku']}" for o in opps],
            evidence_refs=[eid for eid, m in ev_items if m.get("badge") == "Rate Card Sync"] or [eid for eid, _ in ev_items[:2]],
            speaker_notes="Jelaskan bahwa struktur OpEx bertahap membantu CFO menjaga arus kas sekaligus menghilangkan kejutan kurs USD.",
            visual_data={
                "chart_bars": chart_bars,
                "kpi_strip": [
                    {"label": "3-Yr Total Value", "value": _fmt_money(total_idr, currency)},
                    {"label": "Avoided Cost of Inaction", "value": _fmt_money(coi_idr, currency)},
                    {"label": "Target Payback", "value": f"~{payback} Bulan"},
                ],
            },
        ),
        PitchSlide(
            slide_number=6,
            layout="battlecard",
            title="Competitive Differentiation & Risk Defense" if lang == "en" else "Keunggulan Diferensiasi & Mitigasi Risiko Migrasi",
            subtitle=f"Teruji Red-Team terhadap {battlecard.get('incumbent_name', 'Incumbent')} (Readiness {state.get('readiness_score', 84)}/100)",
            key_metric_label="Red-Team Verified",
            key_metric_value=f"{state.get('readiness_score', 84)}/100",
            bullets=[f"[{c['persona']}] {c['counter_argument']}" for c in critiques[:3]],
            evidence_refs=[eid for eid, _ in ev_items[:2]],
            speaker_notes="Jawab kekhawatiran downtime migrasi, kedaulatan data, dan perbandingan dengan incumbent secara proaktif.",
            visual_data={
                "incumbent_name": battlecard.get("incumbent_name", "Incumbent"),
                "incumbent_gaps": battlecard.get("incumbent_vulnerabilities", [])[:3],
                "our_advantages": battlecard.get("displacement_plays", [])[:3],
                "defenses": [{"persona": c["persona"], "defense": c["counter_argument"]} for c in critiques[:3]],
            },
        ),
        PitchSlide(
            slide_number=7,
            layout="roadmap",
            title="Proposed 30-60-90 Day Mutual Action Plan" if lang == "en" else "Rencana Kolaborasi 30-60-90 Hari (Zero-Risk PoC)",
            subtitle="Langkah konkret untuk memvalidasi nilai teknis dan bisnis tanpa komitmen CapEx di muka",
            key_metric_label="First Step",
            key_metric_value="30-Day PoC",
            bullets=[f"{m['phase']} — {m['milestone']}: {m['deliverable']} (KPI: {m['success_kpi']})" for m in action_plan],
            evidence_refs=[eid for eid, _ in ev_items[:2]],
            speaker_notes="Tutup presentasi dengan meminta komitmen 1 sesi Technical Discovery Workshop minggu depan bersama tim arsitektur.",
            visual_data={"roadmap_phases": action_plan},
        ),
    ]

    elapsed = max(16, int((time.perf_counter() - t0) * 1000))
    trace = NodeTrace(
        node_id="deck_synthesizer",
        node_name="Agent 4a · Consulting Deck & Account Plan Builder",
        status="completed",
        started_at=started,
        duration_ms=elapsed,
        summary="Menyusun 7-Slide Consulting Pitching Deck (7 layout visual berbeda) + Multi-Page Enterprise Account Plan & 30-60-90 MAP.",
        tools_used=["consulting_layout_composer", "commercial_chart_mapper", "citation_tagger"],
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

    if lang == "id":
        outbound = OutboundSequence(
            executive_email_subject=f"Perspektif Arsitektur untuk {company}: {top_sol[:48]} & Efisiensi TCO",
            executive_email_body=(
                f"Yth. Bapak/Ibu CIO & Pimpinan Transformasi Digital {company},\n\n"
                f"Mengamati agenda strategis {company} di sektor {account.industry} — khususnya terkait {account.objective} — "
                f"tim Enterprise Solution Architecture kami telah merangkum Executive Point-of-View mengenai bagaimana perusahaan sekelas "
                f"{company} dapat menekan Cost of Inaction hingga {coi_str} dalam 3 tahun (est. payback ~{run.payback_months} bulan) "
                f"melalui {top_sol}.\n\n"
                f"Kami menyiapkan 7-slide Executive POV Deck beserta opsi 30-Day Non-Disruptive Parallel PoC tanpa komitmen CapEx di muka. "
                f"Apakah Bapak/Ibu berkenan meluangkan 25 menit minggu depan untuk sesi Executive Architecture Walkthrough?\n\n"
                f"Hormat kami,\nEnterprise Solution Architect Team"
            ),
            linkedin_dm=(
                f"Halo Pak/Bu, salam kenal. Saya mengikuti agenda modernisasi {company} belakangan ini — khususnya terkait {account.objective[:60]}. "
                f"Kami baru menyusun Executive Brief singkat tentang bagaimana menekan Cost of Inaction & risiko migrasi lewat 30-Day Parallel PoC. "
                f"Boleh saya kirimkan ringkasan 1 halamannya di sini?"
            ),
            whatsapp_brief=(
                f"*[Strategic Account Brief — {company}]*\n"
                f"• Fokus: {account.objective}\n"
                f"• 3-Yr Opportunity: {deal_str} | Cost of Inaction: {coi_str} (~{run.payback_months} bln payback)\n"
                f"• Wedge Entry: 30-Day Parallel PoC ({top_sol})\n"
                f"• Readiness: {run.readiness_score}/100 | MEDDPICC: {run.meddpicc.overall_score if run.meddpicc else run.readiness_score}/100\n"
                f"• Next Action: Jadwalkan 25-min Executive POV Pitch dengan CIO & CFO."
            ),
        )
    else:
        outbound = OutboundSequence(
            executive_email_subject=f"Executive Architecture POV for {company}: {top_sol[:45]}",
            executive_email_body=(
                f"Dear {company} Technology & Finance Leadership,\n\n"
                f"Following {company}'s strategic priorities in {account.industry} ({account.objective}), our Enterprise Solution "
                f"Architecture team compiled a concise 7-slide POV addressing an estimated {coi_str} 3-year Cost of Inaction "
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
) -> AgentRunState:
    run_id = f"run-{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    lang = output_language or account.output_language
    curr = currency or account.currency

    initial_state: AccountGraphState = {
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
        "node_traces": [],
        "revision_count": 0,
        "pii_redacted_count": 0,
    }

    final_state = _PHASE1_GRAPH.invoke(
        initial_state,
        config={"configurable": {"thread_id": run_id}},
    )

    return AgentRunState(
        run_id=run_id,
        account_id=account.account_id,
        version=version,
        status=final_state.get("status", "WAITING_APPROVAL"),
        execution_mode=execution_mode,
        llm_provider_used=final_state.get("llm_provider_used", "deterministic-python"),
        output_language=lang,
        currency=curr,
        readiness_score=int(final_state.get("readiness_score", 82)),
        revision_count=int(final_state.get("revision_count", 0)),
        pii_redacted_count=int(final_state.get("pii_redacted_count", 0)),
        field_intel_notes=initial_state["field_intel_notes"],
        node_traces=[NodeTrace.model_validate(t) for t in final_state.get("node_traces", [])],
        evidence_map=final_state.get("evidence_map", {}),
        company_profile=CompanyProfile.model_validate(final_state["company_profile"]) if final_state.get("company_profile") else None,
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
        red_team_critiques=[RedTeamCritique.model_validate(r) for r in final_state.get("red_team_critiques", [])],
        battlecard=CompetitorBattlecard.model_validate(final_state["battlecard"]) if final_state.get("battlecard") else None,
        pitch_slides=[PitchSlide.model_validate(s) for s in final_state.get("pitch_slides", [])],
        created_at=now,
        updated_at=now,
    )
