"""Cross-App Shared Supabase Bridge (Enterprise AI Solutions Suite).

Reads shared `product_catalog` (Rate Card) & `kb_documents` (RAG KB) created in App #1
(`enterprise-rfp-architect`) from the same Supabase project (`enterprise-ai-suite`) using
the authenticated user's Bearer JWT (preserving strict PostgreSQL RLS), AND executes
1-click Handoff into `rfp_projects` when proactive pitching converts to a formal KAK/TOR/RFP.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.models.schemas import AccountRecord, AgentRunState, HandoffResponse

DEMO_RATE_CARD_SKUS: list[dict[str, Any]] = [
    {
        "service_id": "CONN-SDWAN-01",
        "name": "Managed Enterprise SD-WAN & Dedicated Fiber Redundancy",
        "treatment": "Connectivity",
        "billing_model": "OTC+MRC",
        "uom": "Site / Bulan",
        "otc_idr": 18_500_000,
        "mrc_idr": 9_800_000,
        "margin_pct": 42,
    },
    {
        "service_id": "CLD-SOV-01",
        "name": "Sovereign Hybrid Cloud & Tier-III DRC (UU PDP Ready)",
        "treatment": "Cloud & DC",
        "billing_model": "OTC+MRC",
        "uom": "Klaster / Bulan",
        "otc_idr": 165_000_000,
        "mrc_idr": 82_000_000,
        "margin_pct": 45,
    },
    {
        "service_id": "ICT-SOC-01",
        "name": "Managed 24x7 Cyber Defense SOC & Zero Trust Security",
        "treatment": "ICT Service",
        "billing_model": "OTC+MRC",
        "uom": "Enterprise Tenant / Bulan",
        "otc_idr": 95_000_000,
        "mrc_idr": 58_000_000,
        "margin_pct": 52,
    },
    {
        "service_id": "LIC-DATA-01",
        "name": "Enterprise Data Governance & AI Analytics Platform License",
        "treatment": "License Software",
        "billing_model": "ARC",
        "uom": "Enterprise Suite / Tahun",
        "otc_idr": 0,
        "mrc_idr": 42_000_000,
        "margin_pct": 18,
    },
    {
        "service_id": "HW-EDGE-01",
        "name": "Industrial Edge Gateway & Secure CPE Appliance",
        "treatment": "Hardware / CPE",
        "billing_model": "One-Time",
        "uom": "Unit",
        "otc_idr": 24_500_000,
        "mrc_idr": 0,
        "margin_pct": 26,
    },
]


class SharedSuiteBridge:
    """Connects App #2 seamlessly with App #1 via shared Supabase RLS tables."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _headers(self, access_token: str) -> dict[str, str]:
        return {
            "apikey": self.settings.supabase_publishable_key,
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

    def fetch_shared_rate_card(self, user_id: str, access_token: str = "") -> tuple[list[dict[str, Any]], str]:
        """Return user's Product Catalog SKUs from Supabase `product_catalog` (or synthetic demo for demo-public)."""
        if user_id == "demo-public":
            return DEMO_RATE_CARD_SKUS, "demo_sandbox"

        if not (self.settings.supabase_configured and access_token):
            return [], "offline_local"

        url = f"{self.settings.supabase_url.rstrip('/')}/rest/v1/product_catalog?select=service_id,treatment,billing_model,payload_json,updated_at"
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(url, headers=self._headers(access_token))
            if resp.status_code == 200:
                rows = resp.json()
                normalized: list[dict[str, Any]] = []
                for r in rows:
                    payload = r.get("payload_json") or {}
                    normalized.append(
                        {
                            "service_id": r.get("service_id") or payload.get("service_id", "SKU"),
                            "name": payload.get("name") or payload.get("service_name") or r.get("service_id", "Enterprise Service"),
                            "treatment": r.get("treatment") or payload.get("treatment", "ICT Service"),
                            "billing_model": r.get("billing_model") or payload.get("billing_model", "OTC+MRC"),
                            "uom": payload.get("uom") or "Unit / Bulan",
                            "otc_idr": float(payload.get("otc_idr") or payload.get("otc_price_idr") or 0),
                            "mrc_idr": float(payload.get("mrc_idr") or payload.get("mrc_price_idr") or 0),
                            "margin_pct": float(payload.get("margin_pct") or payload.get("target_margin_pct") or 38),
                        }
                    )
                return normalized, "supabase_live"
        except Exception:
            pass
        return [], "supabase_unreachable"

    def fetch_shared_kb_documents(self, user_id: str, access_token: str = "") -> tuple[list[dict[str, Any]], str]:
        """Fetch user's RAG Knowledge Base document list from shared Supabase `kb_documents`."""
        if user_id == "demo-public":
            return (
                [
                    {
                        "doc_id": "DEMO-KB-01",
                        "filename": "Enterprise_Sovereign_Cloud_Reference_Architecture.pdf",
                        "source_type": "pdf",
                        "page_count": 18,
                        "chunk_count": 42,
                        "embedding_mode": "local_free",
                    },
                    {
                        "doc_id": "DEMO-KB-02",
                        "filename": "Managed_SDWAN_and_SOC_SLA_Playbook_ID.docx",
                        "source_type": "docx",
                        "page_count": 11,
                        "chunk_count": 26,
                        "embedding_mode": "local_free",
                    },
                ],
                "demo_sandbox",
            )

        if not (self.settings.supabase_configured and access_token):
            return [], "offline_local"

        url = f"{self.settings.supabase_url.rstrip('/')}/rest/v1/kb_documents?select=doc_id,filename,source_type,page_count,chunk_count,embedding_mode,created_at&order=created_at.desc"
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(url, headers=self._headers(access_token))
            if resp.status_code == 200:
                return resp.json(), "supabase_live"
        except Exception:
            pass
        return [], "supabase_unreachable"

    def handoff_to_rfp_architect(
        self,
        user_id: str,
        access_token: str,
        account: AccountRecord,
        run: AgentRunState,
    ) -> HandoffResponse:
        """Seed a ready-to-scope project in App #1's `rfp_projects` table + return portable JSON contract."""
        rfp_project_id = f"rfp-handoff-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()

        opp_lines = "\n".join(
            f"- [{o.treatment}] {o.solution_name} (Estimasi Rp {o.deal_value_idr:,.0f} | {o.phase}): {o.rationale}"
            for o in run.whitespace_opportunities
        )
        stakeholders = "\n".join(
            f"- {s.role} ({s.title}): Fokus {', '.join(s.priorities[:2])} | Pain: {s.pain_points[0] if s.pain_points else '-'}"
            for s in run.buying_committee
        )
        brief_text = (
            f"HANDOFF DARI ACCOUNTPILOT (App #2) — TARGET ACCOUNT: {account.company_name}\n"
            f"Industri: {account.industry} | Objektif: {account.objective}\n"
            f"Kompetitor Incumbent: {account.incumbent_competitor}\n"
            f"Skor Kesiapan MEDDPICC: {run.meddpicc.overall_score if run.meddpicc else run.readiness_score}/100\n\n"
            f"RINGKASAN EKSEKUTIF:\n{run.executive_summary}\n\n"
            f"WHITE-SPACE SOLUTION SCOPE:\n{opp_lines}\n\n"
            f"BUYING COMMITTEE:\n{stakeholders}\n"
        )

        sources_json = [
            {
                "source_id": sid,
                "label": meta.get("badge", "OSINT"),
                "title": meta.get("title", sid),
                "excerpt": meta.get("excerpt", ""),
            }
            for sid, meta in list(run.evidence_map.items())[:12]
        ]

        handoff_payload = {
            "id": rfp_project_id,
            "user_id": user_id,
            "title": f"[Pitch Handoff] {account.company_name} — {account.objective[:60]}",
            "client_label": account.company_name,
            "input_type": "rfp",
            "output_language": run.output_language,
            "currency": run.currency,
            "brief_text": brief_text,
            "sources_json": sources_json,
            "net_tco": round(run.total_opportunity_idr if run.currency == "IDR" else run.total_opportunity_usd, 2),
            "created_at": now,
            "updated_at": now,
        }

        synced = False
        if user_id != "demo-public" and access_token and self.settings.supabase_configured:
            url = f"{self.settings.supabase_url.rstrip('/')}/rest/v1/rfp_projects"
            try:
                headers = self._headers(access_token)
                headers["Prefer"] = "return=minimal"
                with httpx.Client(timeout=8.0) as client:
                    resp = client.post(url, headers=headers, json=handoff_payload)
                synced = resp.status_code in (200, 201, 204)
            except Exception:
                synced = False

        msg = (
            f"Berhasil handoff ke tabel Supabase `rfp_projects` (ID: {rfp_project_id}) — langsung muncul di Aplikasi #1 Enterprise RFP Architect!"
            if synced
            else f"Handoff contract `{rfp_project_id}` dibuat (mode sandbox/offline — JSON siap diimpor ke Aplikasi #1)."
        )
        return HandoffResponse(
            account_id=account.account_id,
            rfp_project_id=rfp_project_id,
            synced_to_supabase=synced,
            target_table="public.rfp_projects",
            handoff_payload=handoff_payload,
            message=msg,
        )
