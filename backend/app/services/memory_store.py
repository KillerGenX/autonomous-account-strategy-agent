"""Cumulative AI Learning Memory Store (`public.agent_memory` + Cross-App DB Intelligence).

Makes every user input (Field Intel, Deal Sizer corrections, uploaded client/company docs,
approved strategies, and past App #1 RFP projects) compound into institutional memory so
AccountPilot's autonomous agents get sharper, more realistic, and better priced on every run.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.core.config import Settings, get_settings


class CumulativeMemoryStore:
    """Stores per-user AI learnings in local SQLite + syncs 2-way with Supabase `public.agent_memory`."""

    def __init__(self, db_path: Path | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.db_path = db_path or self.settings.storage_db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS agent_memory (
                    memory_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    account_id TEXT NOT NULL DEFAULT '',
                    company_name TEXT NOT NULL DEFAULT '',
                    industry TEXT NOT NULL DEFAULT '',
                    memory_type TEXT NOT NULL DEFAULT 'field_intel',
                    summary TEXT NOT NULL,
                    detail_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_local_agent_memory_user
                    ON agent_memory (user_id, created_at DESC);
                """
            )

    def _sb_headers(self, access_token: str) -> dict[str, str]:
        return {
            "apikey": self.settings.supabase_publishable_key,
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        }

    def record_memory(
        self,
        user_id: str,
        memory_type: str,
        summary: str,
        *,
        account_id: str = "",
        company_name: str = "",
        industry: str = "",
        detail: dict[str, Any] | None = None,
        access_token: str = "",
    ) -> dict[str, Any]:
        clean_summary = " ".join((summary or "").split()).strip()[:600]
        if not clean_summary:
            return {}
        mem_id = f"mem-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        detail_obj = detail or {}

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_memory
                    (memory_id, user_id, account_id, company_name, industry, memory_type, summary, detail_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mem_id,
                    user_id,
                    account_id,
                    company_name,
                    industry,
                    memory_type,
                    clean_summary,
                    json.dumps(detail_obj, ensure_ascii=False),
                    now,
                ),
            )

        synced = False
        if user_id != "demo-public" and access_token and self.settings.supabase_configured:
            try:
                url = f"{self.settings.supabase_url.rstrip('/')}/rest/v1/agent_memory"
                with httpx.Client(timeout=5.0) as client:
                    resp = client.post(
                        url,
                        headers=self._sb_headers(access_token),
                        json={
                            "memory_id": mem_id,
                            "user_id": user_id,
                            "account_id": account_id,
                            "company_name": company_name,
                            "industry": industry,
                            "memory_type": memory_type,
                            "summary": clean_summary,
                            "detail_json": detail_obj,
                            "created_at": now,
                        },
                    )
                    synced = resp.status_code in (200, 201, 204)
            except Exception:
                synced = False

        return {
            "memory_id": mem_id,
            "account_id": account_id,
            "company_name": company_name,
            "industry": industry,
            "memory_type": memory_type,
            "summary": clean_summary,
            "detail": detail_obj,
            "created_at": now,
            "synced_to_supabase": synced,
        }

    def list_memories(
        self,
        user_id: str,
        access_token: str = "",
        limit: int = 30,
    ) -> tuple[list[dict[str, Any]], str]:
        """List memories merged from Supabase (if available) + local SQLite cache."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_memory WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        local_items = [
            {
                "memory_id": r["memory_id"],
                "account_id": r["account_id"],
                "company_name": r["company_name"],
                "industry": r["industry"],
                "memory_type": r["memory_type"],
                "summary": r["summary"],
                "detail": json.loads(r["detail_json"] or "{}"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

        sync_status = "demo_sandbox" if user_id == "demo-public" else "local_only"
        if user_id != "demo-public" and access_token and self.settings.supabase_configured:
            try:
                url = (
                    f"{self.settings.supabase_url.rstrip('/')}/rest/v1/agent_memory"
                    f"?select=memory_id,account_id,company_name,industry,memory_type,summary,detail_json,created_at"
                    f"&order=created_at.desc&limit={limit}"
                )
                with httpx.Client(timeout=6.0) as client:
                    resp = client.get(url, headers=self._sb_headers(access_token))
                if resp.status_code == 200:
                    sync_status = "supabase_live"
                    remote = resp.json() or []
                    seen = {m["memory_id"] for m in local_items}
                    for r in remote:
                        if r.get("memory_id") not in seen:
                            local_items.append(
                                {
                                    "memory_id": r["memory_id"],
                                    "account_id": r.get("account_id", ""),
                                    "company_name": r.get("company_name", ""),
                                    "industry": r.get("industry", ""),
                                    "memory_type": r.get("memory_type", "field_intel"),
                                    "summary": r.get("summary", ""),
                                    "detail": r.get("detail_json") or {},
                                    "created_at": r.get("created_at", ""),
                                }
                            )
                    local_items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
                elif resp.status_code in (400, 404):
                    sync_status = "schema_missing"
            except Exception:
                sync_status = "local_only"

        return local_items[:limit], sync_status

    def delete_memory(self, user_id: str, memory_id: str, access_token: str = "") -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM agent_memory WHERE user_id = ? AND memory_id = ?",
                (user_id, memory_id),
            )
            deleted = cur.rowcount > 0
        if user_id != "demo-public" and access_token and self.settings.supabase_configured:
            try:
                url = f"{self.settings.supabase_url.rstrip('/')}/rest/v1/agent_memory?memory_id=eq.{memory_id}"
                with httpx.Client(timeout=5.0) as client:
                    client.delete(url, headers=self._sb_headers(access_token))
            except Exception:
                pass
        return deleted

    def fetch_cross_app_rfp_projects(
        self,
        user_id: str,
        access_token: str = "",
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        """Read past RFP/KAK/TOR deals from App #1 (`public.rfp_projects`) via RLS JWT so AI learns past pricing/scopes."""
        if user_id == "demo-public" or not (access_token and self.settings.supabase_configured):
            return []
        try:
            url = (
                f"{self.settings.supabase_url.rstrip('/')}/rest/v1/rfp_projects"
                f"?select=id,title,client_label,input_type,currency,net_tco,brief_text,updated_at"
                f"&order=updated_at.desc&limit={limit}"
            )
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(url, headers=self._sb_headers(access_token))
            if resp.status_code == 200:
                return resp.json() or []
        except Exception:
            pass
        return []

    def fetch_past_account_learnings(
        self,
        user_id: str,
        current_account_id: str = "",
        limit: int = 6,
    ) -> list[dict[str, Any]]:
        """Inspect user's own previous runs in SQLite (both same account & other accounts) for pricing/strategy continuity."""
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT r.account_id, r.version, r.status, r.payload_json, a.company_name, a.industry
                    FROM agent_runs r
                    JOIN agent_accounts a ON a.account_id = r.account_id
                    WHERE r.user_id = ?
                    ORDER BY r.updated_at DESC
                    LIMIT ?
                    """,
                    (user_id, limit * 2),
                ).fetchall()
        except Exception:
            return []

        summaries: list[dict[str, Any]] = []
        seen_acc: set[str] = set()
        for r in rows:
            aid = str(r["account_id"])
            if aid in seen_acc:
                continue
            seen_acc.add(aid)
            try:
                p = json.loads(r["payload_json"])
            except Exception:
                continue
            opps = p.get("whitespace_opportunities") or []
            opp_brief = "; ".join(
                f"{o.get('treatment')}: {o.get('solution_name')} ({o.get('unit_count')} {o.get('unit_label')} = Rp {float(o.get('deal_value_idr') or 0)/1e9:.2f}M)"
                for o in opps[:3]
            )
            summaries.append(
                {
                    "is_same_account": aid == current_account_id,
                    "company_name": str(r["company_name"]),
                    "industry": str(r["industry"]),
                    "version": int(r["version"]),
                    "status": str(r["status"]),
                    "total_idr": float(p.get("total_opportunity_idr") or 0),
                    "solutions_brief": opp_brief,
                    "reviewer_note": str(p.get("reviewer_note") or "")[:180],
                }
            )
            if len(summaries) >= limit:
                break
        return summaries

    def build_unified_db_context(
        self,
        *,
        user_id: str,
        account_id: str,
        company_name: str,
        industry: str,
        access_token: str = "",
    ) -> tuple[str, list[str]]:
        """Assemble ALL institutional DB intelligence (memories + past runs + App #1 RFPs) for AI prompt injection."""
        memories, mem_src = self.list_memories(user_id, access_token=access_token, limit=24)
        rfp_projects = self.fetch_cross_app_rfp_projects(user_id, access_token=access_token, limit=6)
        past_runs = self.fetch_past_account_learnings(user_id, current_account_id=account_id, limit=5)

        ind_low = (industry or "").lower()
        comp_low = (company_name or "").lower()

        # Prioritize memories about THIS account first, then same industry, then general seller/pricing corrections
        def _rank(m: dict[str, Any]) -> tuple[int, str]:
            if m.get("account_id") == account_id or (comp_low and comp_low in str(m.get("company_name", "")).lower()):
                return (0, str(m.get("created_at", "")))
            if m.get("memory_type") in ("sizing_correction", "company_update", "approved_strategy"):
                return (1, str(m.get("created_at", "")))
            if ind_low and ind_low[:5] in str(m.get("industry", "")).lower():
                return (2, str(m.get("created_at", "")))
            return (3, str(m.get("created_at", "")))

        ranked_mems = sorted(memories, key=_rank)[:12]

        sections: list[str] = []
        sources_used: list[str] = []

        if ranked_mems:
            lines = [
                f"- [{m['memory_type'].upper()}] ({m.get('company_name') or 'Umum'}): {m['summary']}"
                for m in ranked_mems
            ]
            sections.append("### Pembelajaran & Koreksi Tersimpan di Database (`agent_memory`):\n" + "\n".join(lines))
            sources_used.append(f"{len(ranked_mems)} Learned Memories ({'Supabase' if mem_src == 'supabase_live' else 'Local DB'})")

        same_acc_runs = [r for r in past_runs if r["is_same_account"]]
        other_runs = [r for r in past_runs if not r["is_same_account"]]
        if same_acc_runs:
            r0 = same_acc_runs[0]
            sections.append(
                f"### Riwayat Strategi Sebelumnya untuk {company_name} (v{r0['version']} · {r0['status']}):\n"
                f"Total sebelumnya: Rp {r0['total_idr']/1e9:.2f} Miliar | Solusi: {r0['solutions_brief']}"
                + (f"\nCatatan reviewer: {r0['reviewer_note']}" if r0["reviewer_note"] else "")
            )
            sources_used.append(f"Previous Run v{r0['version']} History")

        if other_runs:
            lines = [
                f"- {r['company_name']} ({r['industry']}, {r['status']}): Total Rp {r['total_idr']/1e9:.2f}M — {r['solutions_brief']}"
                for r in other_runs[:3]
            ]
            sections.append("### Benchmark Akun Lain di Database Anda:\n" + "\n".join(lines))
            sources_used.append(f"{min(3, len(other_runs))} Historical Account Benchmarks")

        if rfp_projects:
            lines = [
                f"- [{p.get('input_type', 'rfp').upper()}] {p.get('client_label') or p.get('title')}: "
                f"TCO {p.get('currency', 'IDR')} {float(p.get('net_tco') or 0):,.0f} — {str(p.get('brief_text') or '')[:160]}"
                for p in rfp_projects[:4]
            ]
            sections.append("### Riwayat Proyek RFP / KAK / TOR dari App #1 (`rfp_projects`):\n" + "\n".join(lines))
            sources_used.append(f"{min(4, len(rfp_projects))} App #1 RFP Projects")

        return "\n\n".join(sections), sources_used
