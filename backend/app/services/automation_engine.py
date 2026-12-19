"""Real Background Autonomous Watchlist Scheduler & RFC-5545 Calendar (.ics) Automation Engine."""

from __future__ import annotations

import asyncio
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.models.schemas import AccountRecord, AgentRunState
from app.services.account_store import AccountStore
from app.services.agent_graph import _fmt_money
from app.services.intelligence_harvester import harvest_web_and_news
from app.services.webhook_dispatcher import dispatch_webhook


def _ics_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def export_discovery_calendar_ics(account: AccountRecord, run: AgentRunState) -> str:
    """Generate a ready-to-open RFC-5545 (.ics) Calendar Invite for a 30-min C-Level Discovery Call."""
    now = datetime.now(timezone.utc)
    # Schedule next weekday at 03:00 UTC (10:00 WIB)
    target = (now + timedelta(days=1)).replace(hour=3, minute=0, second=0, microsecond=0)
    while target.weekday() >= 5:
        target += timedelta(days=1)
    end = target + timedelta(minutes=30)

    top_sol = run.whitespace_opportunities[0].solution_name if run.whitespace_opportunities else account.objective
    summary = f"Executive POV & Discovery: {account.company_name} — {top_sol[:55]}"

    q_lines = []
    for p in run.buying_committee[:3]:
        if p.discovery_questions:
            q_lines.append(f"- [{p.role}] {p.discovery_questions[0]}")

    description = (
        f"ACCOUNTPILOT EXECUTIVE DISCOVERY AGENDA — {account.company_name}\\n"
        f"Objective: {account.objective}\\n"
        f"Est. 3-Yr Value: {_fmt_money(run.total_opportunity_idr, run.currency)} | "
        f"Cost of Inaction: {_fmt_money(run.cost_of_inaction_idr, run.currency)}\\n\\n"
        f"PROPOSED 30-MIN AGENDA:\\n"
        f"1. (5m) Executive POV & Observed Business Signals\\n"
        f"2. (15m) Targeted Discovery Validation:\\n"
        + "\\n".join(q_lines)
        + "\\n3. (10m) Agree 30-Day Zero-Risk Parallel PoC Scope & Mutual Action Plan"
    )

    dtstamp = now.strftime("%Y%m%dT%H%M%SZ")
    dtstart = target.strftime("%Y%m%dT%H%M%SZ")
    dtend = end.strftime("%Y%m%dT%H%M%SZ")
    uid = f"accountpilot-{run.run_id}@enterprise-suite.local"

    return "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//AccountPilot//Enterprise Solution Architecture Suite//EN",
            "METHOD:PUBLISH",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{dtstamp}",
            f"DTSTART:{dtstart}",
            f"DTEND:{dtend}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"DESCRIPTION:{_ics_escape(description)}",
            "STATUS:CONFIRMED",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )


class WatchlistAutomationEngine:
    """Persists & executes autonomous background monitoring jobs for target accounts."""

    def __init__(self, db_path: Path | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.db_path = db_path or self.settings.storage_db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._task: asyncio.Task[Any] | None = None
        self.running = False

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_watch_rules (
                    account_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    interval_hours INTEGER NOT NULL DEFAULT 24,
                    auto_webhook_on_delta INTEGER NOT NULL DEFAULT 1,
                    auto_refresh_strategy INTEGER NOT NULL DEFAULT 0,
                    last_run_at TEXT,
                    next_run_at TEXT,
                    last_result_summary TEXT NOT NULL DEFAULT 'Scheduled & standby',
                    runs_executed INTEGER NOT NULL DEFAULT 0
                )
                """
            )

    def upsert_rule(
        self,
        user_id: str,
        account_id: str,
        interval_hours: int = 24,
        auto_webhook_on_delta: bool = True,
        auto_refresh_strategy: bool = False,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        next_run = (now + timedelta(hours=interval_hours)).isoformat() if interval_hours > 0 else None
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_watch_rules (
                    account_id, user_id, interval_hours, auto_webhook_on_delta,
                    auto_refresh_strategy, next_run_at, last_result_summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(account_id) DO UPDATE SET
                    interval_hours = excluded.interval_hours,
                    auto_webhook_on_delta = excluded.auto_webhook_on_delta,
                    auto_refresh_strategy = excluded.auto_refresh_strategy,
                    next_run_at = excluded.next_run_at
                """,
                (
                    account_id,
                    user_id,
                    interval_hours,
                    1 if auto_webhook_on_delta else 0,
                    1 if auto_refresh_strategy else 0,
                    next_run,
                    f"Auto-monitor active every {interval_hours}h" if interval_hours > 0 else "Paused (manual only)",
                ),
            )
        return self.get_rule(user_id, account_id) or {}

    def get_rule(self, user_id: str, account_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT * FROM agent_watch_rules WHERE user_id = ? AND account_id = ?",
                (user_id, account_id),
            ).fetchone()
        if not r:
            return None
        return dict(r)

    def delete_rule(self, user_id: str, account_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM agent_watch_rules WHERE user_id = ? AND account_id = ?",
                (user_id, account_id),
            )

    def list_rules(self, user_id: str, valid_account_ids: set[str] | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_watch_rules WHERE user_id = ? ORDER BY interval_hours DESC",
                (user_id,),
            ).fetchall()
            rules = [dict(r) for r in rows]
            if valid_account_ids is not None:
                orphans = [r["account_id"] for r in rules if r["account_id"] not in valid_account_ids]
                if orphans:
                    conn.executemany(
                        "DELETE FROM agent_watch_rules WHERE user_id = ? AND account_id = ?",
                        [(user_id, aid) for aid in orphans],
                    )
                rules = [r for r in rules if r["account_id"] in valid_account_ids]
        return rules

    def execute_account_automation(
        self,
        store: AccountStore,
        user_id: str,
        account_id: str,
        access_token: str = "",
    ) -> dict[str, Any]:
        """Run full autonomous pipeline for 1 account: OSINT delta scan -> auto-alert enabled webhooks -> audit log."""
        acc = store.get_account(user_id, account_id)
        if not acc:
            return {"ok": False, "error": "Account not found"}

        rule = self.get_rule(user_id, account_id) or self.upsert_rule(user_id, account_id, 24, True, False)
        now = datetime.now(timezone.utc)
        found, note = harvest_web_and_news(
            company_name=acc.company_name,
            industry=acc.industry,
            account_id=account_id,
            custom_query=f'"{acc.company_name}" ekspansi investasi teknologi berita terbaru',
            max_results=5,
            include_news_rss=True,
        )
        _, new_count = store.add_signals(user_id, account_id, found, mark_new_as_delta=True, access_token=access_token)
        store.mark_scanned(user_id, account_id)

        webhooks_fired = 0
        deliveries = []
        if rule.get("auto_webhook_on_delta", 1) and new_count > 0:
            runs = store.list_runs(user_id, account_id)
            if runs:
                latest_run = runs[0]
                for wh in [w for w in store.list_webhooks(user_id) if w.enabled]:
                    dlv = dispatch_webhook(wh, acc, latest_run)
                    deliveries.append(dlv.model_dump())
                    webhooks_fired += 1

        summary = (
            f"Auto-scan selesai: +{new_count} sinyal delta baru, {webhooks_fired} webhook alert terkirim."
            if new_count > 0
            else f"Auto-scan selesai: tidak ada delta baru ({note[:90]})."
        )
        interval = int(rule.get("interval_hours", 24))
        next_run = (now + timedelta(hours=interval)).isoformat() if interval > 0 else None

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE agent_watch_rules
                SET last_run_at = ?, next_run_at = ?, last_result_summary = ?, runs_executed = runs_executed + 1
                WHERE user_id = ? AND account_id = ?
                """,
                (now.isoformat(), next_run, summary, user_id, account_id),
            )

        store.log_audit(
            user_id,
            account_id,
            "",
            "autopilot-scheduler",
            "AUTONOMOUS_WATCHLIST_TRIGGER",
            summary,
            access_token,
        )
        return {
            "ok": True,
            "account_id": account_id,
            "company_name": acc.company_name,
            "new_signals_found": new_count,
            "webhooks_fired": webhooks_fired,
            "deliveries": deliveries,
            "summary": summary,
            "next_run_at": next_run,
        }

    async def _loop(self) -> None:
        self.running = True
        while self.running:
            try:
                now_iso = datetime.now(timezone.utc).isoformat()
                with self._connect() as conn:
                    due = conn.execute(
                        "SELECT user_id, account_id FROM agent_watch_rules WHERE interval_hours > 0 AND next_run_at IS NOT NULL AND next_run_at <= ?",
                        (now_iso,),
                    ).fetchall()
                if due:
                    store = AccountStore(db_path=self.db_path)
                    for row in due:
                        self.execute_account_automation(store, row["user_id"], row["account_id"])
            except Exception:
                pass
            await asyncio.sleep(60)

    def start(self) -> None:
        if not self._task or self._task.done():
            self._task = asyncio.create_task(self._loop())

    def stop(self) -> None:
        self.running = False
        if self._task and not self._task.done():
            self._task.cancel()


_GLOBAL_ENGINE = WatchlistAutomationEngine()


def get_automation_engine() -> WatchlistAutomationEngine:
    return _GLOBAL_ENGINE
