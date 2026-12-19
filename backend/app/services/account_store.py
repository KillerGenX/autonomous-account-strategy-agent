"""Multi-user isolated persistence for Target Accounts, OSINT Signals, Versioned Agent Runs, Webhooks & Audit Logs.

Uses local SQLite for fast deterministic operations & offline Demo/CI, and mirrors writes/reads to
shared Supabase RLS tables (`agent_accounts`, `agent_signals`, `agent_runs`, `agent_webhooks`, `agent_audit_logs`)
when an authenticated Supabase Bearer JWT is active.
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
from app.models.schemas import (
    AccountCreateRequest,
    AccountRecord,
    AccountUpdateRequest,
    AgentRunState,
    AuditLogEntry,
    SignalItem,
    WebhookConfig,
    WebhookCreateRequest,
)


class AccountStore:
    """Strict per-user data isolation: authenticated users start at 0 accounts; only `demo-public` seeds 2 sandbox accounts."""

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
                CREATE TABLE IF NOT EXISTS app_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS agent_accounts (
                    account_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    company_name TEXT NOT NULL,
                    industry TEXT NOT NULL,
                    website_url TEXT NOT NULL DEFAULT '',
                    objective TEXT NOT NULL DEFAULT '',
                    incumbent_competitor TEXT NOT NULL DEFAULT '',
                    output_language TEXT NOT NULL DEFAULT 'id',
                    currency TEXT NOT NULL DEFAULT 'IDR',
                    watchlist_enabled INTEGER NOT NULL DEFAULT 1,
                    notes TEXT NOT NULL DEFAULT '',
                    last_scanned_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS agent_signals (
                    signal_id TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    is_delta INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (account_id, signal_id)
                );
                CREATE TABLE IF NOT EXISTS agent_runs (
                    run_id TEXT PRIMARY KEY,
                    account_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    readiness_score INTEGER NOT NULL DEFAULT 0,
                    total_opportunity_idr REAL NOT NULL DEFAULT 0,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS agent_webhooks (
                    webhook_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    target_url TEXT NOT NULL,
                    simulate_delivery INTEGER NOT NULL DEFAULT 1,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS agent_audit_logs (
                    log_id TEXT PRIMARY KEY,
                    account_id TEXT NOT NULL,
                    run_id TEXT NOT NULL DEFAULT '',
                    user_id TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                """
            )

    def _sb_headers(self, access_token: str) -> dict[str, str]:
        return {
            "apikey": self.settings.supabase_publishable_key,
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        }

    def _sb_upsert(self, table: str, access_token: str, payload: dict[str, Any]) -> None:
        if not (self.settings.supabase_configured and access_token):
            return
        url = f"{self.settings.supabase_url.rstrip('/')}/rest/v1/{table}"
        try:
            with httpx.Client(timeout=5.0) as client:
                client.post(url, headers=self._sb_headers(access_token), json=payload)
        except Exception:
            pass

    def _sb_delete(self, table: str, filter_qs: str, access_token: str) -> None:
        if not (self.settings.supabase_configured and access_token):
            return
        url = f"{self.settings.supabase_url.rstrip('/')}/rest/v1/{table}?{filter_qs}"
        try:
            with httpx.Client(timeout=5.0) as client:
                client.delete(url, headers=self._sb_headers(access_token))
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Demo-Only One-Time Synthetic Seeding (NEVER runs for real users!)
    # ------------------------------------------------------------------
    def ensure_demo_seeded(self, user_id: str) -> None:
        if user_id != "demo-public":
            return
        with self._connect() as conn:
            done = conn.execute("SELECT value FROM app_meta WHERE key = 'demo_accounts_seeded_v1'").fetchone()
            if done:
                return
            conn.execute("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('demo_accounts_seeded_v1', '1')")

        now = datetime.now(timezone.utc).isoformat()
        acc1 = self.create_account(
            user_id="demo-public",
            req=AccountCreateRequest(
                company_name="PT Bank Nusantara Digital Tbk",
                industry="Banking & Financial Services",
                website_url="https://nusantaradigital-synthetic.example.id",
                objective="Modernisasi Sovereign Cloud DRC, SD-WAN 180 Cabang & Managed SOC 24x7",
                incumbent_competitor="Global Hyperscaler Direct & Legacy MPLS Telco",
                output_language="id",
                currency="IDR",
                watchlist_enabled=True,
                notes="Synthetic demo scenario — Bank Buku 3/4 dengan agenda kepatuhan POJK & UU PDP serta efisiensi biaya MPLS legacy.",
            ),
            account_id_override="acc-demo-bank-nusantara",
        )
        acc2 = self.create_account(
            user_id="demo-public",
            req=AccountCreateRequest(
                company_name="PT Borneo Energi Mineral Tbk",
                industry="Mining & Energy",
                website_url="https://borneoenergi-synthetic.example.id",
                objective="Private 5G Site Connectivity, Edge Telemetry & Hybrid Cloud ERP Migration",
                incumbent_competitor="Satellite Legacy Provider & On-Premises SI",
                output_language="id",
                currency="IDR",
                watchlist_enabled=True,
                notes="Synthetic demo scenario — Tambang & smelter Kalimantan Timur yang menargetkan operasional autonomous fleet dan transisi CapEx ke OpEx.",
            ),
            account_id_override="acc-demo-borneo-mineral",
        )

        demo_signals_1 = [
            SignalItem(
                signal_id="SIG-BNK001",
                account_id=acc1.account_id,
                source_type="document",
                source_badge="Annual Report · Hal. 18",
                title="Target Ekspansi Transaksi Digital +38% & Kepatuhan Penuh UU PDP 2026",
                url_or_file="Annual_Report_Bank_Nusantara_2025.pdf",
                page_ref="Hal. 18",
                excerpt="Perseroan mengalokasikan belanja IT Rp 420 Miliar untuk modernisasi Core Banking, pemenuhan data residency dalam negeri sesuai UU PDP & POJK, serta ketahanan DRC aktif-aktif dengan RPO < 5 menit.",
                category="regulation",
                confidence=0.95,
                is_delta=False,
                created_at=now,
            ),
            SignalItem(
                signal_id="SIG-BNK002",
                account_id=acc1.account_id,
                source_type="news_rss",
                source_badge="News RSS · Bisnis",
                title="Bank Nusantara Perluas 35 Smart Branch & Keluhkan Biaya MPLS Legacy",
                url_or_file="https://news-synthetic.example.id/bank-nusantara-sdwan",
                page_ref="News",
                excerpt="Direktur IT menyampaikan tantangan bottleneck konektivitas di 180 kantor cabang dan rencana transisi bertahap ke arsitektur SD-WAN hybrid demi menekan biaya bandwidth hingga 28%.",
                category="expansion",
                confidence=0.91,
                is_delta=False,
                created_at=now,
            ),
            SignalItem(
                signal_id="SIG-BNK003",
                account_id=acc1.account_id,
                source_type="field_intel",
                source_badge="Field Intel",
                title="Catatan Account Manager: Kontrak MPLS Incumbent Berakhir Q4 & CFO Fokus OpEx",
                url_or_file="manual-input",
                page_ref="AM Brief",
                excerpt="Kontrak MPLS dengan telco incumbent akan habis dalam 7 bulan. CFO baru menginstruksikan konversi belanja CapEx hardware cabang ke skema Managed Service OpEx (OTC ringan + MRC 36 bulan).",
                category="competitor",
                confidence=0.94,
                is_delta=True,
                created_at=now,
            ),
            SignalItem(
                signal_id="SIG-BNK004",
                account_id=acc1.account_id,
                source_type="web_search",
                source_badge="Web OSINT",
                title="Audit Keamanan Siber OJK Menuntut Visibilitas SOC 24x7 & Zero Trust",
                url_or_file="https://osint-synthetic.example.id/ojk-cyber-resilience",
                page_ref="Web",
                excerpt="Tim CISO saat ini mengalami kekurangan analis SOC shift malam dan menargetkan integrasi SIEM/SOAR terkelola untuk menurunkan Mean Time to Respond (MTTR) di bawah 15 menit.",
                category="tech_stack",
                confidence=0.89,
                is_delta=False,
                created_at=now,
            ),
        ]
        self.add_signals("demo-public", acc1.account_id, demo_signals_1)

        demo_signals_2 = [
            SignalItem(
                signal_id="SIG-MNG001",
                account_id=acc2.account_id,
                source_type="document",
                source_badge="Public Expose · Hal. 9",
                title="Pembangunan Smelter Fase 2 & Otomasi Armada Tambang Kalimantan Timur",
                url_or_file="Public_Expose_Borneo_Energi_2026.pdf",
                page_ref="Hal. 9",
                excerpt="Komisioning smelter baru menuntut konektivitas latensi rendah (<20ms) di 4 pit tambang untuk telemetri truk hauling, CCTV AI safety, dan integrasi real-time ke ERP pusat.",
                category="expansion",
                confidence=0.93,
                is_delta=False,
                created_at=now,
            ),
            SignalItem(
                signal_id="SIG-MNG002",
                account_id=acc2.account_id,
                source_type="field_intel",
                source_badge="Field Intel",
                title="Pain Point VP Operations: Downtime Satelit Legacy Rp 1,8 Miliar/Bulan",
                url_or_file="manual-input",
                page_ref="Site Visit",
                excerpt="Gangguan cuaca pada link satelit lama menyebabkan blind-spot telemetri rata-rata 14 jam/bulan yang berdampak pada keterlambatan dispatching hauling dan penalti SLA pengiriman.",
                category="pain_point",
                confidence=0.92,
                is_delta=True,
                created_at=now,
            ),
            SignalItem(
                signal_id="SIG-MNG003",
                account_id=acc2.account_id,
                source_type="news_rss",
                source_badge="News RSS · ESG",
                title="Mandat Pelaporan ESG & Efisiensi Energi Berbasis Data Real-Time",
                url_or_file="https://news-synthetic.example.id/borneo-esg-2026",
                page_ref="News",
                excerpt="Investor global menuntut dashboard pelaporan emisi dan keselamatan kerja terverifikasi yang bersumber langsung dari sensor IoT lapangan ke platform data governance dalam negeri.",
                category="regulation",
                confidence=0.87,
                is_delta=False,
                created_at=now,
            ),
        ]
        self.add_signals("demo-public", acc2.account_id, demo_signals_2)

        # Seed 2 ready-to-test sandbox webhooks strictly for demo-public
        self.create_webhook(
            "demo-public",
            WebhookCreateRequest(
                name="Slack #enterprise-deals-alert (Sandbox)",
                channel="slack",
                target_url="https://hooks.slack.sandbox.local/services/T000/B000/DEMO",
                simulate_delivery=True,
                enabled=True,
            ),
        )
        self.create_webhook(
            "demo-public",
            WebhookCreateRequest(
                name="CRM Pipeline Sync — HubSpot/Salesforce (Sandbox)",
                channel="crm",
                target_url="https://api.crm.sandbox.local/v1/deals/sync",
                simulate_delivery=True,
                enabled=True,
            ),
        )

    # ------------------------------------------------------------------
    # Account CRUD
    # ------------------------------------------------------------------
    def create_account(
        self,
        user_id: str,
        req: AccountCreateRequest,
        access_token: str = "",
        account_id_override: str | None = None,
    ) -> AccountRecord:
        now = datetime.now(timezone.utc).isoformat()
        account_id = account_id_override or f"acc-{uuid.uuid4().hex[:10]}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_accounts (
                    account_id, user_id, company_name, industry, website_url,
                    objective, incumbent_competitor, output_language, currency,
                    watchlist_enabled, notes, last_scanned_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    account_id,
                    user_id,
                    req.company_name.strip(),
                    req.industry.strip(),
                    req.website_url.strip(),
                    req.objective.strip(),
                    req.incumbent_competitor.strip(),
                    req.output_language,
                    req.currency,
                    1 if req.watchlist_enabled else 0,
                    req.notes.strip(),
                    None,
                    now,
                    now,
                ),
            )
        if user_id != "demo-public":
            self._sb_upsert(
                "agent_accounts",
                access_token,
                {
                    "account_id": account_id,
                    "user_id": user_id,
                    "company_name": req.company_name.strip(),
                    "industry": req.industry.strip(),
                    "website_url": req.website_url.strip(),
                    "objective": req.objective.strip(),
                    "incumbent_competitor": req.incumbent_competitor.strip(),
                    "output_language": req.output_language,
                    "currency": req.currency,
                    "watchlist_enabled": req.watchlist_enabled,
                    "notes": req.notes.strip(),
                    "created_at": now,
                    "updated_at": now,
                },
            )
        self.log_audit(user_id, account_id, "", "user", "ACCOUNT_CREATED", f"Target account created: {req.company_name}", access_token)
        return self.get_account(user_id, account_id)  # type: ignore[return-value]

    def _hydrate_account(self, conn: sqlite3.Connection, row: sqlite3.Row) -> AccountRecord:
        aid = row["account_id"]
        sig_row = conn.execute(
            "SELECT COUNT(*) as total, COALESCE(SUM(is_delta), 0) as deltas FROM agent_signals WHERE account_id = ?",
            (aid,),
        ).fetchone()
        run_row = conn.execute(
            """
            SELECT version, status, readiness_score, total_opportunity_idr, payload_json
            FROM agent_runs
            WHERE account_id = ?
            ORDER BY version DESC LIMIT 1
            """,
            (aid,),
        ).fetchone()
        latest_kyc_risk: str | None = None
        latest_footprint: str | None = None
        if run_row and run_row["payload_json"]:
            try:
                p = json.loads(run_row["payload_json"])
                kyc = p.get("kyc_profile") or {}
                if isinstance(kyc, dict):
                    latest_kyc_risk = kyc.get("kyc_credit_risk")
                    latest_footprint = kyc.get("operational_scale")
            except Exception:
                pass
        return AccountRecord(
            account_id=aid,
            user_id=row["user_id"],
            company_name=row["company_name"],
            industry=row["industry"],
            website_url=row["website_url"],
            objective=row["objective"],
            incumbent_competitor=row["incumbent_competitor"],
            output_language=row["output_language"],
            currency=row["currency"],
            watchlist_enabled=bool(row["watchlist_enabled"]),
            notes=row["notes"],
            signal_count=int(sig_row["total"]) if sig_row else 0,
            delta_signal_count=int(sig_row["deltas"]) if sig_row else 0,
            latest_run_status=run_row["status"] if run_row else "IDLE",
            latest_readiness_score=int(run_row["readiness_score"]) if run_row else None,
            latest_opportunity_idr=float(run_row["total_opportunity_idr"]) if run_row else 0.0,
            latest_run_version=int(run_row["version"]) if run_row else 0,
            latest_kyc_risk=latest_kyc_risk,
            latest_footprint=latest_footprint,
            last_scanned_at=row["last_scanned_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_accounts(self, user_id: str) -> list[AccountRecord]:
        self.ensure_demo_seeded(user_id)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_accounts WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
            return [self._hydrate_account(conn, r) for r in rows]

    def get_account(self, user_id: str, account_id: str) -> AccountRecord | None:
        self.ensure_demo_seeded(user_id)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM agent_accounts WHERE user_id = ? AND account_id = ?",
                (user_id, account_id),
            ).fetchone()
            if not row:
                return None
            return self._hydrate_account(conn, row)

    def update_account(
        self,
        user_id: str,
        account_id: str,
        req: AccountUpdateRequest,
        access_token: str = "",
    ) -> AccountRecord | None:
        existing = self.get_account(user_id, account_id)
        if not existing:
            return None
        now = datetime.now(timezone.utc).isoformat()
        updated = {
            "company_name": req.company_name if req.company_name is not None else existing.company_name,
            "industry": req.industry if req.industry is not None else existing.industry,
            "website_url": req.website_url if req.website_url is not None else existing.website_url,
            "objective": req.objective if req.objective is not None else existing.objective,
            "incumbent_competitor": req.incumbent_competitor if req.incumbent_competitor is not None else existing.incumbent_competitor,
            "output_language": req.output_language if req.output_language is not None else existing.output_language,
            "currency": req.currency if req.currency is not None else existing.currency,
            "watchlist_enabled": req.watchlist_enabled if req.watchlist_enabled is not None else existing.watchlist_enabled,
            "notes": req.notes if req.notes is not None else existing.notes,
        }
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE agent_accounts SET
                    company_name = ?, industry = ?, website_url = ?, objective = ?,
                    incumbent_competitor = ?, output_language = ?, currency = ?,
                    watchlist_enabled = ?, notes = ?, updated_at = ?
                WHERE user_id = ? AND account_id = ?
                """,
                (
                    updated["company_name"],
                    updated["industry"],
                    updated["website_url"],
                    updated["objective"],
                    updated["incumbent_competitor"],
                    updated["output_language"],
                    updated["currency"],
                    1 if updated["watchlist_enabled"] else 0,
                    updated["notes"],
                    now,
                    user_id,
                    account_id,
                ),
            )
        if user_id != "demo-public":
            self._sb_upsert(
                "agent_accounts",
                access_token,
                {"account_id": account_id, "user_id": user_id, **updated, "updated_at": now},
            )
        return self.get_account(user_id, account_id)

    def delete_account(self, user_id: str, account_id: str, access_token: str = "") -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM agent_accounts WHERE user_id = ? AND account_id = ?",
                (user_id, account_id),
            )
            if cur.rowcount == 0:
                return False
            conn.execute("DELETE FROM agent_signals WHERE user_id = ? AND account_id = ?", (user_id, account_id))
            conn.execute("DELETE FROM agent_runs WHERE user_id = ? AND account_id = ?", (user_id, account_id))
            conn.execute("DELETE FROM agent_audit_logs WHERE user_id = ? AND account_id = ?", (user_id, account_id))
        if user_id != "demo-public":
            self._sb_delete("agent_accounts", f"account_id=eq.{account_id}", access_token)
        return True

    def mark_scanned(self, user_id: str, account_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE agent_accounts SET last_scanned_at = ?, updated_at = ? WHERE user_id = ? AND account_id = ?",
                (now, now, user_id, account_id),
            )

    # ------------------------------------------------------------------
    # Signals CRUD & Delta Detection
    # ------------------------------------------------------------------
    def list_signals(self, user_id: str, account_id: str) -> list[SignalItem]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM agent_signals WHERE user_id = ? AND account_id = ? ORDER BY created_at DESC",
                (user_id, account_id),
            ).fetchall()
        return [SignalItem.model_validate_json(r["payload_json"]) for r in rows]

    def add_signals(
        self,
        user_id: str,
        account_id: str,
        signals: list[SignalItem],
        mark_new_as_delta: bool = False,
        access_token: str = "",
    ) -> tuple[list[SignalItem], int]:
        """Insert deduplicated signals. Returns (all_inserted_new_signals, new_count)."""
        existing_ids = {s.signal_id for s in self.list_signals(user_id, account_id)}
        inserted: list[SignalItem] = []
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            for sig in signals:
                if sig.signal_id in existing_ids:
                    continue
                if mark_new_as_delta:
                    sig = sig.model_copy(update={"is_delta": True})
                conn.execute(
                    """
                    INSERT OR IGNORE INTO agent_signals (signal_id, account_id, user_id, payload_json, is_delta, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sig.signal_id,
                        account_id,
                        user_id,
                        sig.model_dump_json(),
                        1 if sig.is_delta else 0,
                        sig.created_at or now,
                    ),
                )
                existing_ids.add(sig.signal_id)
                inserted.append(sig)
            if inserted:
                conn.execute(
                    "UPDATE agent_accounts SET updated_at = ? WHERE user_id = ? AND account_id = ?",
                    (now, user_id, account_id),
                )
        if user_id != "demo-public" and access_token:
            for sig in inserted:
                self._sb_upsert(
                    "agent_signals",
                    access_token,
                    {
                        "signal_id": sig.signal_id,
                        "account_id": account_id,
                        "user_id": user_id,
                        "source_type": sig.source_type,
                        "category": sig.category,
                        "is_delta": sig.is_delta,
                        "payload_json": sig.model_dump(),
                        "created_at": sig.created_at or now,
                    },
                )
        return inserted, len(inserted)

    def delete_signal(self, user_id: str, account_id: str, signal_id: str, access_token: str = "") -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM agent_signals WHERE user_id = ? AND account_id = ? AND signal_id = ?",
                (user_id, account_id, signal_id),
            )
            deleted = cur.rowcount > 0
        if deleted and user_id != "demo-public":
            self._sb_delete("agent_signals", f"account_id=eq.{account_id}&signal_id=eq.{signal_id}", access_token)
        return deleted

    def clear_delta_flags(self, user_id: str, account_id: str) -> None:
        sigs = self.list_signals(user_id, account_id)
        with self._connect() as conn:
            for s in sigs:
                if s.is_delta:
                    clean = s.model_copy(update={"is_delta": False})
                    conn.execute(
                        "UPDATE agent_signals SET is_delta = 0, payload_json = ? WHERE user_id = ? AND account_id = ? AND signal_id = ?",
                        (clean.model_dump_json(), user_id, account_id, s.signal_id),
                    )

    # ------------------------------------------------------------------
    # Versioned Agent Runs
    # ------------------------------------------------------------------
    def next_run_version(self, user_id: str, account_id: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(version), 0) as max_v FROM agent_runs WHERE user_id = ? AND account_id = ?",
                (user_id, account_id),
            ).fetchone()
        return int(row["max_v"]) + 1 if row else 1

    def save_run(self, user_id: str, run: AgentRunState, access_token: str = "") -> AgentRunState:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_runs (
                    run_id, account_id, user_id, version, status,
                    readiness_score, total_opportunity_idr, payload_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    status = excluded.status,
                    readiness_score = excluded.readiness_score,
                    total_opportunity_idr = excluded.total_opportunity_idr,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (
                    run.run_id,
                    run.account_id,
                    user_id,
                    run.version,
                    run.status,
                    run.readiness_score,
                    run.total_opportunity_idr,
                    run.model_dump_json(),
                    run.created_at,
                    run.updated_at,
                ),
            )
            conn.execute(
                "UPDATE agent_accounts SET updated_at = ? WHERE user_id = ? AND account_id = ?",
                (run.updated_at, user_id, run.account_id),
            )
        if user_id != "demo-public":
            self._sb_upsert(
                "agent_runs",
                access_token,
                {
                    "run_id": run.run_id,
                    "account_id": run.account_id,
                    "user_id": user_id,
                    "version": run.version,
                    "status": run.status,
                    "readiness_score": run.readiness_score,
                    "total_opportunity_idr": run.total_opportunity_idr,
                    "payload_json": run.model_dump(),
                    "created_at": run.created_at,
                    "updated_at": run.updated_at,
                },
            )
        return run

    def list_runs(self, user_id: str, account_id: str) -> list[AgentRunState]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM agent_runs WHERE user_id = ? AND account_id = ? ORDER BY version DESC",
                (user_id, account_id),
            ).fetchall()
        return [AgentRunState.model_validate_json(r["payload_json"]) for r in rows]

    def get_run(self, user_id: str, run_id: str) -> AgentRunState | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM agent_runs WHERE user_id = ? AND run_id = ?",
                (user_id, run_id),
            ).fetchone()
        if not row:
            return None
        return AgentRunState.model_validate_json(row["payload_json"])

    # ------------------------------------------------------------------
    # Webhooks & Audit Logs
    # ------------------------------------------------------------------
    def create_webhook(self, user_id: str, req: WebhookCreateRequest, access_token: str = "") -> WebhookConfig:
        wid = f"wh-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        cfg = WebhookConfig(
            webhook_id=wid,
            user_id=user_id,
            name=req.name.strip(),
            channel=req.channel,
            target_url=req.target_url.strip(),
            simulate_delivery=req.simulate_delivery,
            enabled=req.enabled,
            created_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_webhooks (webhook_id, user_id, name, channel, target_url, simulate_delivery, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cfg.webhook_id,
                    cfg.user_id,
                    cfg.name,
                    cfg.channel,
                    cfg.target_url,
                    1 if cfg.simulate_delivery else 0,
                    1 if cfg.enabled else 0,
                    cfg.created_at,
                ),
            )
        if user_id != "demo-public":
            self._sb_upsert("agent_webhooks", access_token, cfg.model_dump())
        return cfg

    def list_webhooks(self, user_id: str) -> list[WebhookConfig]:
        self.ensure_demo_seeded(user_id)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_webhooks WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
        return [
            WebhookConfig(
                webhook_id=r["webhook_id"],
                user_id=r["user_id"],
                name=r["name"],
                channel=r["channel"],
                target_url=r["target_url"],
                simulate_delivery=bool(r["simulate_delivery"]),
                enabled=bool(r["enabled"]),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def delete_webhook(self, user_id: str, webhook_id: str, access_token: str = "") -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM agent_webhooks WHERE user_id = ? AND webhook_id = ?",
                (user_id, webhook_id),
            )
            ok = cur.rowcount > 0
        if ok and user_id != "demo-public":
            self._sb_delete("agent_webhooks", f"webhook_id=eq.{webhook_id}", access_token)
        return ok

    def log_audit(
        self,
        user_id: str,
        account_id: str,
        run_id: str,
        actor: str,
        action: str,
        detail: str,
        access_token: str = "",
    ) -> AuditLogEntry:
        entry = AuditLogEntry(
            log_id=f"aud-{uuid.uuid4().hex[:10]}",
            account_id=account_id,
            run_id=run_id,
            actor=actor,
            action=action,
            detail=detail,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_audit_logs (log_id, account_id, run_id, user_id, actor, action, detail, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.log_id,
                    entry.account_id,
                    entry.run_id,
                    user_id,
                    entry.actor,
                    entry.action,
                    entry.detail,
                    entry.timestamp,
                ),
            )
        if user_id != "demo-public":
            self._sb_upsert(
                "agent_audit_logs",
                access_token,
                {**entry.model_dump(), "user_id": user_id},
            )
        return entry

    def list_audit_logs(self, user_id: str, account_id: str | None = None, limit: int = 50) -> list[AuditLogEntry]:
        with self._connect() as conn:
            if account_id:
                rows = conn.execute(
                    "SELECT * FROM agent_audit_logs WHERE user_id = ? AND account_id = ? ORDER BY timestamp DESC LIMIT ?",
                    (user_id, account_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM agent_audit_logs WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?",
                    (user_id, limit),
                ).fetchall()
        return [
            AuditLogEntry(
                log_id=r["log_id"],
                account_id=r["account_id"],
                run_id=r["run_id"],
                actor=r["actor"],
                action=r["action"],
                detail=r["detail"],
                timestamp=r["timestamp"],
            )
            for r in rows
        ]
