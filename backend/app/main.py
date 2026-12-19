"""FastAPI v2.0 Application for AccountPilot — Autonomous Enterprise Account Strategy & Automation Suite."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.security import AuthenticatedUser, CredentialVault, resolve_user
from app.models.schemas import (
    AccountCreateRequest,
    AccountUpdateRequest,
    AgentRunRequest,
    AutopilotLaunchRequest,
    ByokVaultSaveRequest,
    CurrencyCode,
    ExecutionMode,
    HitlDecisionRequest,
    OutputLanguage,
    PasteIntelRequest,
    UrlScrapeRequest,
    WatchlistScanResponse,
    WatchScheduleRequest,
    WebhookConfig,
    WebhookCreateRequest,
    WebSearchRequest,
)
from app.services.account_store import AccountStore
from app.services.agent_graph import build_post_approval_deliverables, execute_account_strategy_graph
from app.services.auto_profiler import infer_company_profile
from app.services.automation_engine import (
    WatchlistAutomationEngine,
    export_discovery_calendar_ics,
    get_automation_engine,
)
from app.services.intelligence_harvester import (
    harvest_web_and_news,
    parse_pasted_intel,
    parse_uploaded_file,
    scrape_urls,
)
from app.services.pdf_exporter import export_account_brief_markdown, export_account_brief_pdf
from app.services.pptx_exporter import export_pitch_deck_pptx
from app.services.shared_suite_store import SharedSuiteBridge
from app.services.webhook_dispatcher import build_channel_payload, dispatch_webhook

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    engine = get_automation_engine()
    engine.start()
    try:
        yield
    finally:
        engine.stop()


app = FastAPI(
    title=settings.app_name,
    version="2.0.0",
    lifespan=lifespan,
    description=(
        "AccountPilot v2.0 — 1-Box Autonomous Enterprise Account Intelligence, Consulting-Grade "
        "Strategic Account Plan PDF, 7-Slide Visual Pitching Deck (.pptx), HITL Governance & Background Automation."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_store() -> AccountStore:
    return AccountStore()


def get_vault() -> CredentialVault:
    return CredentialVault()


def get_suite() -> SharedSuiteBridge:
    return SharedSuiteBridge()


def get_scheduler() -> WatchlistAutomationEngine:
    return get_automation_engine()


# ==============================================================================
# HEALTH & SUITE SYNC
# ==============================================================================
@app.get("/api/v1/health")
async def health(
    user: AuthenticatedUser = Depends(resolve_user),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "version": "2.0.0",
        "orchestrator": "langgraph-stategraph",
        "scheduler_active": scheduler.running,
        "supabase_configured": settings.supabase_configured,
        "user": {
            "user_id": user.user_id,
            "email": user.email,
            "is_authenticated": user.is_authenticated,
            "mode": "live_rls" if user.is_authenticated else "demo_sandbox",
        },
    }


@app.get("/api/v1/suite/sync")
async def suite_sync(
    user: AuthenticatedUser = Depends(resolve_user),
    suite: SharedSuiteBridge = Depends(get_suite),
) -> dict[str, Any]:
    rate_card, rc_source = suite.fetch_shared_rate_card(user.user_id, user.access_token)
    kb_docs, kb_source = suite.fetch_shared_kb_documents(user.user_id, user.access_token)
    return {
        "rate_card_source": rc_source,
        "rate_card_count": len(rate_card),
        "rate_card": rate_card,
        "kb_source": kb_source,
        "kb_count": len(kb_docs),
        "kb_documents": kb_docs,
    }


# ==============================================================================
# ZERO-FRICTION 1-BOX AUTO-PILOT LAUNCHPAD (AI THINKS FIRST FROM SECOND 0!)
# ==============================================================================
async def _execute_autopilot_pipeline(
    target_prompt: str,
    notes: str,
    website_url: str,
    execution_mode: ExecutionMode,
    output_language: OutputLanguage,
    currency: CurrencyCode,
    watch_interval_hours: int,
    uploaded_files: list[tuple[str, bytes]],
    user: AuthenticatedUser,
    store: AccountStore,
    vault: CredentialVault,
    suite: SharedSuiteBridge,
    scheduler: WatchlistAutomationEngine,
) -> dict[str, Any]:
    user_creds = (
        vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
        if execution_mode == "live_byok"
        else {}
    )

    # Step 1: Agent 0 — AI Auto-Profiler thinks first!
    profile = infer_company_profile(
        target_prompt=target_prompt,
        notes=notes,
        execution_mode=execution_mode,
        user_creds=user_creds,
        output_language=output_language,
    )

    # Step 2: Create account workspace automatically
    acc = store.create_account(
        user_id=user.user_id,
        req=AccountCreateRequest(
            company_name=profile.company_name,
            industry=profile.inferred_industry,
            website_url=website_url.strip(),
            objective=profile.recommended_wedge,
            incumbent_competitor=profile.likely_incumbent,
            output_language=output_language,
            currency=currency,
            watchlist_enabled=watch_interval_hours > 0,
            notes=notes.strip(),
        ),
        access_token=user.access_token,
    )

    # Step 3: Multi-Angle Automated OSINT Harvesting (Web + News RSS + Website + Uploaded PDFs + Notes)
    all_new_signals = []
    for q in profile.search_queries[:2]:
        found, _ = harvest_web_and_news(
            company_name=profile.company_name,
            industry=profile.inferred_industry,
            account_id=acc.account_id,
            custom_query=q,
            max_results=4,
            include_news_rss=True,
        )
        all_new_signals.extend(found)

    if website_url.strip():
        url_sigs, _ = scrape_urls([website_url.strip()], acc.account_id)
        all_new_signals.extend(url_sigs)

    for fname, raw in uploaded_files:
        all_new_signals.extend(parse_uploaded_file(fname, raw, acc.account_id))

    if notes.strip() and len(notes.strip()) >= 10:
        all_new_signals.extend(parse_pasted_intel("Initial Context / Field Intel", notes.strip(), acc.account_id, "field_intel"))

    _, added_count = store.add_signals(user.user_id, acc.account_id, all_new_signals, access_token=user.access_token)
    store.mark_scanned(user.user_id, acc.account_id)

    # Step 4: Execute Full LangGraph Multi-Agent Pipeline -> Account Plan + 7-Slide Consulting Deck
    signals = store.list_signals(user.user_id, acc.account_id)
    rate_card, _ = suite.fetch_shared_rate_card(user.user_id, user.access_token)
    kb_docs, _ = suite.fetch_shared_kb_documents(user.user_id, user.access_token)
    version = store.next_run_version(user.user_id, acc.account_id)

    run_state = execute_account_strategy_graph(
        account=acc,
        signals=signals,
        rate_card=rate_card,
        kb_docs=kb_docs,
        version=version,
        execution_mode=execution_mode,
        user_creds=user_creds,
        output_language=output_language,
        currency=currency,
        incumbent_competitor=profile.likely_incumbent,
        focus_objective=profile.recommended_wedge,
        field_intel_notes=[notes.strip()] if notes.strip() else [],
    )
    store.save_run(user.user_id, run_state, access_token=user.access_token)

    # Step 5: Register Autonomous Background Watchlist Schedule
    rule = scheduler.upsert_rule(
        user_id=user.user_id,
        account_id=acc.account_id,
        interval_hours=watch_interval_hours,
        auto_webhook_on_delta=True,
        auto_refresh_strategy=False,
    )

    store.log_audit(
        user.user_id,
        acc.account_id,
        run_state.run_id,
        "autopilot-agent",
        "AUTOPILOT_END_TO_END_LAUNCH",
        f"Auto-profiled {profile.company_name} ({profile.inferred_industry}) · +{added_count} OSINT/doc signals · Run v{version} Readiness {run_state.readiness_score}/100",
        user.access_token,
    )

    hydrated = store.get_account(user.user_id, acc.account_id)
    return {
        "account": hydrated.model_dump() if hydrated else acc.model_dump(),
        "profile": profile.model_dump(),
        "signals_added": added_count,
        "run": run_state.model_dump(),
        "automation_rule": rule,
    }


@app.post("/api/v1/autopilot/launch")
async def autopilot_launch(
    req: AutopilotLaunchRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    vault: CredentialVault = Depends(get_vault),
    suite: SharedSuiteBridge = Depends(get_suite),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    """1-Box Zero-Friction Launch: Type company name -> AI profiles, harvests OSINT, runs LangGraph & builds Account Plan + Pitch Deck."""
    return await _execute_autopilot_pipeline(
        target_prompt=req.target_prompt,
        notes=req.notes,
        website_url=req.website_url,
        execution_mode=req.execution_mode,
        output_language=req.output_language,
        currency=req.currency,
        watch_interval_hours=req.watch_interval_hours,
        uploaded_files=[],
        user=user,
        store=store,
        vault=vault,
        suite=suite,
        scheduler=scheduler,
    )


@app.post("/api/v1/autopilot/launch-with-files")
async def autopilot_launch_with_files(
    target_prompt: str = Form(...),
    notes: str = Form(default=""),
    website_url: str = Form(default=""),
    execution_mode: ExecutionMode = Form(default="free_python"),
    output_language: OutputLanguage = Form(default="id"),
    currency: CurrencyCode = Form(default="IDR"),
    watch_interval_hours: int = Form(default=24),
    files: list[UploadFile] = File(default=[]),
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    vault: CredentialVault = Depends(get_vault),
    suite: SharedSuiteBridge = Depends(get_suite),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    """1-Box Zero-Friction Launch supporting optional attached Annual Report PDF / DOCX / XLSX."""
    blobs: list[tuple[str, bytes]] = []
    for f in files:
        if f.filename:
            blobs.append((f.filename, await f.read()))
    return await _execute_autopilot_pipeline(
        target_prompt=target_prompt,
        notes=notes,
        website_url=website_url,
        execution_mode=execution_mode,
        output_language=output_language,
        currency=currency,
        watch_interval_hours=watch_interval_hours,
        uploaded_files=blobs,
        user=user,
        store=store,
        vault=vault,
        suite=suite,
        scheduler=scheduler,
    )


# ==============================================================================
# ACCOUNTS CRUD
# ==============================================================================
@app.get("/api/v1/accounts")
async def list_accounts(
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    accounts = store.list_accounts(user.user_id)
    total_opp_idr = sum(a.latest_opportunity_idr for a in accounts)
    scored = [a.latest_readiness_score for a in accounts if a.latest_readiness_score is not None]
    avg_readiness = round(sum(scored) / len(scored), 1) if scored else None
    total_signals = sum(a.signal_count for a in accounts)
    total_deltas = sum(a.delta_signal_count for a in accounts)
    return {
        "accounts": [a.model_dump() for a in accounts],
        "metrics": {
            "total_accounts": len(accounts),
            "total_opportunity_idr": total_opp_idr,
            "avg_readiness_score": avg_readiness,
            "total_signals": total_signals,
            "total_deltas": total_deltas,
        },
    }


@app.post("/api/v1/accounts")
async def create_account(
    req: AccountCreateRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    acc = store.create_account(user.user_id, req, access_token=user.access_token)
    return {"account": acc.model_dump()}


@app.get("/api/v1/accounts/{account_id}")
async def get_account_detail(
    account_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    signals = store.list_signals(user.user_id, account_id)
    runs = store.list_runs(user.user_id, account_id)
    audits = store.list_audit_logs(user.user_id, account_id=account_id, limit=40)
    watch_rule = scheduler.get_rule(user.user_id, account_id)
    return {
        "account": acc.model_dump(),
        "signals": [s.model_dump() for s in signals],
        "runs": [r.model_dump() for r in runs],
        "audit_logs": [a.model_dump() for a in audits],
        "watch_rule": watch_rule,
    }


@app.patch("/api/v1/accounts/{account_id}")
async def update_account(
    account_id: str,
    req: AccountUpdateRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    acc = store.update_account(user.user_id, account_id, req, access_token=user.access_token)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    return {"account": acc.model_dump()}


@app.delete("/api/v1/accounts/{account_id}")
async def delete_account(
    account_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    ok = store.delete_account(user.user_id, account_id, access_token=user.access_token)
    if not ok:
        raise HTTPException(status_code=404, detail="Target account not found.")
    return {"deleted": True, "account_id": account_id}


# ==============================================================================
# MULTI-SOURCE OSINT, URL SCRAPING, DOCUMENT UPLOAD & WATCHLIST SCAN
# ==============================================================================
@app.post("/api/v1/accounts/{account_id}/signals/web-search")
async def signal_web_search(
    account_id: str,
    req: WebSearchRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    found, note = harvest_web_and_news(
        company_name=acc.company_name,
        industry=acc.industry,
        account_id=account_id,
        custom_query=req.query,
        max_results=req.max_results,
        include_news_rss=req.include_news_rss,
    )
    inserted, new_count = store.add_signals(user.user_id, account_id, found, access_token=user.access_token)
    store.mark_scanned(user.user_id, account_id)
    store.log_audit(
        user.user_id,
        account_id,
        "",
        user.email,
        "OSINT_WEB_SEARCH",
        f"Harvested {new_count} new signals via Web/News RSS ({req.query or acc.company_name})",
        user.access_token,
    )
    return {
        "new_count": new_count,
        "message": note,
        "inserted": [s.model_dump() for s in inserted],
        "signals": [s.model_dump() for s in store.list_signals(user.user_id, account_id)],
    }


@app.post("/api/v1/accounts/{account_id}/signals/scrape-urls")
async def signal_scrape_urls(
    account_id: str,
    req: UrlScrapeRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    found, errors = scrape_urls(req.urls, account_id)
    inserted, new_count = store.add_signals(user.user_id, account_id, found, access_token=user.access_token)
    store.log_audit(
        user.user_id,
        account_id,
        "",
        user.email,
        "URL_SCRAPE",
        f"Scraped {len(req.urls)} URL(s) -> {new_count} new signals ({len(errors)} skipped)",
        user.access_token,
    )
    return {
        "new_count": new_count,
        "errors": errors,
        "inserted": [s.model_dump() for s in inserted],
        "signals": [s.model_dump() for s in store.list_signals(user.user_id, account_id)],
    }


@app.post("/api/v1/accounts/{account_id}/signals/upload")
async def signal_upload_files(
    account_id: str,
    files: list[UploadFile] = File(...),
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    all_found = []
    file_names = []
    for f in files:
        raw = await f.read()
        fname = f.filename or "document.txt"
        file_names.append(fname)
        all_found.extend(parse_uploaded_file(fname, raw, account_id))

    inserted, new_count = store.add_signals(user.user_id, account_id, all_found, access_token=user.access_token)
    store.log_audit(
        user.user_id,
        account_id,
        "",
        user.email,
        "DOCUMENT_INGEST",
        f"Parsed {', '.join(file_names)} -> {new_count} cited signals",
        user.access_token,
    )
    return {
        "new_count": new_count,
        "files_processed": file_names,
        "inserted": [s.model_dump() for s in inserted],
        "signals": [s.model_dump() for s in store.list_signals(user.user_id, account_id)],
    }


@app.post("/api/v1/accounts/{account_id}/signals/paste")
async def signal_paste_intel(
    account_id: str,
    req: PasteIntelRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    parsed = parse_pasted_intel(req.title, req.content, account_id, source_type=req.source_type)
    inserted, new_count = store.add_signals(user.user_id, account_id, parsed, access_token=user.access_token)
    store.log_audit(
        user.user_id,
        account_id,
        "",
        user.email,
        "FIELD_INTEL_ADDED",
        f"Added '{req.title}' ({new_count} new signals)",
        user.access_token,
    )
    return {
        "new_count": new_count,
        "inserted": [s.model_dump() for s in inserted],
        "signals": [s.model_dump() for s in store.list_signals(user.user_id, account_id)],
    }


@app.delete("/api/v1/accounts/{account_id}/signals/{signal_id}")
async def delete_signal(
    account_id: str,
    signal_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    ok = store.delete_signal(user.user_id, account_id, signal_id, access_token=user.access_token)
    if not ok:
        raise HTTPException(status_code=404, detail="Signal not found.")
    return {"deleted": True, "signal_id": signal_id}


@app.post("/api/v1/accounts/{account_id}/watchlist/scan", response_model=WatchlistScanResponse)
async def watchlist_scan_account(
    account_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> WatchlistScanResponse:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")

    query = f'"{acc.company_name}" investasi teknologi ekspansi berita terbaru'
    found, note = harvest_web_and_news(
        company_name=acc.company_name,
        industry=acc.industry,
        account_id=account_id,
        custom_query=query,
        max_results=5,
        include_news_rss=True,
    )
    _, new_count = store.add_signals(
        user.user_id,
        account_id,
        found,
        mark_new_as_delta=True,
        access_token=user.access_token,
    )
    store.mark_scanned(user.user_id, account_id)
    all_signals = store.list_signals(user.user_id, account_id)
    refresh_rec = new_count > 0 and acc.latest_run_version > 0

    store.log_audit(
        user.user_id,
        account_id,
        "",
        "watchlist-agent",
        "WATCHLIST_DELTA_SCAN",
        f"Watchlist scan complete: {new_count} delta signal(s) found. Refresh recommended: {refresh_rec}.",
        user.access_token,
    )
    return WatchlistScanResponse(
        account_id=account_id,
        company_name=acc.company_name,
        new_signals_found=new_count,
        total_signals=len(all_signals),
        strategy_refresh_recommended=refresh_rec,
        summary=(
            f"Ditemukan {new_count} sinyal delta baru — disarankan re-run LangGraph untuk memperbarui Account Plan & Pitching Deck!"
            if new_count > 0
            else f"Watchlist aktif & up-to-date ({note})"
        ),
        signals=all_signals,
    )


# ==============================================================================
# AUTONOMOUS BACKGROUND AUTOMATION SCHEDULER ENDPOINTS
# ==============================================================================
@app.get("/api/v1/automation/status")
async def automation_status(
    user: AuthenticatedUser = Depends(resolve_user),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    rules = scheduler.list_rules(user.user_id)
    active_count = sum(1 for r in rules if int(r.get("interval_hours", 0)) > 0)
    total_runs = sum(int(r.get("runs_executed", 0)) for r in rules)
    return {
        "engine_running": scheduler.running,
        "active_schedules": active_count,
        "total_autonomous_runs": total_runs,
        "rules": rules,
    }


@app.post("/api/v1/accounts/{account_id}/automation/schedule")
async def set_watch_schedule(
    account_id: str,
    req: WatchScheduleRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    rule = scheduler.upsert_rule(
        user_id=user.user_id,
        account_id=account_id,
        interval_hours=req.interval_hours,
        auto_webhook_on_delta=req.auto_webhook_on_delta,
        auto_refresh_strategy=req.auto_refresh_strategy,
    )
    store.log_audit(
        user.user_id,
        account_id,
        "",
        user.email,
        "AUTOMATION_SCHEDULE_UPDATED",
        f"Auto-Watchlist set to every {req.interval_hours}h (auto-webhook={req.auto_webhook_on_delta}).",
        user.access_token,
    )
    return {"rule": rule}


@app.post("/api/v1/accounts/{account_id}/automation/trigger-now")
async def trigger_automation_now(
    account_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    """Execute the full autonomous watchlist -> delta detection -> auto-webhook alert pipeline immediately."""
    res = scheduler.execute_account_automation(store, user.user_id, account_id, access_token=user.access_token)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Account not found"))
    return res


# ==============================================================================
# LANGGRAPH MULTI-AGENT EXECUTION & HITL APPROVAL GATE
# ==============================================================================
@app.post("/api/v1/accounts/{account_id}/agent/run")
async def run_agent_workflow(
    account_id: str,
    req: AgentRunRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    vault: CredentialVault = Depends(get_vault),
    suite: SharedSuiteBridge = Depends(get_suite),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")

    signals = store.list_signals(user.user_id, account_id)
    if req.auto_osint and len(signals) == 0:
        found, _ = harvest_web_and_news(acc.company_name, acc.industry, account_id, max_results=5)
        store.add_signals(user.user_id, account_id, found, access_token=user.access_token)
        signals = store.list_signals(user.user_id, account_id)

    field_notes: list[str] = []
    if req.field_intel_override.strip():
        field_notes.append(req.field_intel_override.strip())
        injected = parse_pasted_intel(
            "Field Intel (Pre-Run Guidance)",
            req.field_intel_override.strip(),
            account_id,
            source_type="field_intel",
        )
        store.add_signals(user.user_id, account_id, injected, access_token=user.access_token)
        signals = store.list_signals(user.user_id, account_id)

    rate_card, _ = suite.fetch_shared_rate_card(user.user_id, user.access_token)
    kb_docs, _ = suite.fetch_shared_kb_documents(user.user_id, user.access_token)
    user_creds = (
        vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
        if req.execution_mode == "live_byok"
        else {}
    )
    version = store.next_run_version(user.user_id, account_id)

    run_state = execute_account_strategy_graph(
        account=acc,
        signals=signals,
        rate_card=rate_card,
        kb_docs=kb_docs,
        version=version,
        execution_mode=req.execution_mode,
        user_creds=user_creds,
        output_language=req.output_language or acc.output_language,
        currency=req.currency or acc.currency,
        incumbent_competitor=req.incumbent_competitor or acc.incumbent_competitor,
        focus_objective=req.focus_objective or acc.objective,
        field_intel_notes=field_notes,
    )
    store.save_run(user.user_id, run_state, access_token=user.access_token)
    store.clear_delta_flags(user.user_id, account_id)
    store.log_audit(
        user.user_id,
        account_id,
        run_state.run_id,
        "langgraph-agent",
        "AGENT_RUN_WAITING_APPROVAL",
        f"Run v{version} ({req.execution_mode}) reached HITL Gate · Readiness {run_state.readiness_score}/100 · Revisions: {run_state.revision_count}",
        user.access_token,
    )
    return {
        "run": run_state.model_dump(),
        "account": store.get_account(user.user_id, account_id).model_dump(),  # type: ignore[union-attr]
    }


@app.post("/api/v1/accounts/{account_id}/agent/runs/{run_id}/hitl")
async def hitl_decision(
    account_id: str,
    run_id: str,
    req: HitlDecisionRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    vault: CredentialVault = Depends(get_vault),
    suite: SharedSuiteBridge = Depends(get_suite),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    run = store.get_run(user.user_id, run_id)
    if not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Agent run not found.")

    now = datetime.now(timezone.utc).isoformat()

    if req.decision == "reject":
        updated = run.model_copy(
            update={
                "status": "REJECTED",
                "reviewer_note": req.reviewer_note or "Rejected at HITL Gate by Enterprise Architect.",
                "updated_at": now,
            }
        )
        store.save_run(user.user_id, updated, access_token=user.access_token)
        store.log_audit(user.user_id, account_id, run_id, user.email, "HITL_REJECTED", updated.reviewer_note, user.access_token)
        return {"run": updated.model_dump(), "decision": "reject"}

    if req.decision == "revise":
        intel_text = (req.field_intel_injection or req.reviewer_note).strip()
        if not intel_text:
            raise HTTPException(status_code=400, detail="Provide field intel or revision instructions before re-running.")

        superseded = run.model_copy(
            update={"status": "REVISION_REQUESTED", "reviewer_note": intel_text, "updated_at": now}
        )
        store.save_run(user.user_id, superseded, access_token=user.access_token)

        injected = parse_pasted_intel(
            f"HITL Field Intel (v{run.version} -> v{run.version + 1})",
            intel_text,
            account_id,
            source_type="field_intel",
        )
        store.add_signals(user.user_id, account_id, injected, access_token=user.access_token)
        signals = store.list_signals(user.user_id, account_id)

        rate_card, _ = suite.fetch_shared_rate_card(user.user_id, user.access_token)
        kb_docs, _ = suite.fetch_shared_kb_documents(user.user_id, user.access_token)
        user_creds = (
            vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
            if run.execution_mode == "live_byok"
            else {}
        )
        next_version = store.next_run_version(user.user_id, account_id)
        combined_notes = [*run.field_intel_notes, intel_text]

        new_run = execute_account_strategy_graph(
            account=acc,
            signals=signals,
            rate_card=rate_card,
            kb_docs=kb_docs,
            version=next_version,
            execution_mode=run.execution_mode,
            user_creds=user_creds,
            output_language=run.output_language,
            currency=run.currency,
            incumbent_competitor=acc.incumbent_competitor,
            focus_objective=acc.objective,
            field_intel_notes=combined_notes,
        )
        store.save_run(user.user_id, new_run, access_token=user.access_token)
        store.log_audit(
            user.user_id,
            account_id,
            new_run.run_id,
            user.email,
            "HITL_FIELD_INTEL_RERUN",
            f"Injected Field Intel & regenerated Account Plan v{next_version}: {intel_text[:140]}",
            user.access_token,
        )
        return {"run": new_run.model_dump(), "decision": "revise", "previous_run_id": run_id}

    # decision == "approve"
    playbook, outbound, disp_trace = build_post_approval_deliverables(acc, run)
    updated_traces = [
        t.model_copy(update={"status": "completed", "summary": f"HITL Approved by {user.email}. {req.reviewer_note}".strip()})
        if t.node_id == "hitl_gate"
        else t
        for t in run.node_traces
    ]
    updated_traces.append(disp_trace)

    approved_run = run.model_copy(
        update={
            "status": "COMPLETED",
            "reviewer_note": req.reviewer_note or "Approved for Executive Pitch & Automation Dispatch.",
            "discovery_playbook": playbook,
            "outbound_sequence": outbound,
            "node_traces": updated_traces,
            "updated_at": now,
        }
    )

    deliveries = list(run.webhook_deliveries)
    if req.dispatch_webhooks:
        all_hooks = [w for w in store.list_webhooks(user.user_id) if w.enabled]
        if req.webhook_ids:
            all_hooks = [w for w in all_hooks if w.webhook_id in req.webhook_ids]
        for hook in all_hooks:
            deliveries.append(dispatch_webhook(hook, acc, approved_run))

    final_run = approved_run.model_copy(update={"webhook_deliveries": deliveries})
    store.save_run(user.user_id, final_run, access_token=user.access_token)
    store.log_audit(
        user.user_id,
        account_id,
        run_id,
        user.email,
        "HITL_APPROVED_DISPATCHED",
        f"Approved Run v{run.version} & dispatched {len(deliveries)} webhook(s) + Calendar/Outreach actions.",
        user.access_token,
    )
    return {"run": final_run.model_dump(), "decision": "approve", "webhooks_dispatched": len(deliveries)}


# ==============================================================================
# EXPORTS (PPTX DECK, MULTI-PAGE ACCOUNT PLAN PDF, CALENDAR .ICS, MD, CRM JSON)
# ==============================================================================
@app.get("/api/v1/accounts/{account_id}/runs/{run_id}/export/pptx")
async def export_pptx(
    account_id: str,
    run_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> Response:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    data = export_pitch_deck_pptx(acc, run)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in acc.company_name)[:40]
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="Executive_PitchDeck_{safe_name}_v{run.version}.pptx"'},
    )


@app.get("/api/v1/accounts/{account_id}/runs/{run_id}/export/pdf")
async def export_pdf(
    account_id: str,
    run_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> Response:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    data = export_account_brief_pdf(acc, run)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in acc.company_name)[:40]
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Strategic_Account_Plan_{safe_name}_v{run.version}.pdf"'},
    )


@app.get("/api/v1/accounts/{account_id}/runs/{run_id}/export/calendar-ics")
async def export_calendar_ics(
    account_id: str,
    run_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> Response:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    ics = export_discovery_calendar_ics(acc, run)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in acc.company_name)[:40]
    return Response(
        content=ics.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Discovery_Call_{safe_name}.ics"'},
    )


@app.get("/api/v1/accounts/{account_id}/runs/{run_id}/export/markdown")
async def export_md(
    account_id: str,
    run_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> Response:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    md = export_account_brief_markdown(acc, run)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in acc.company_name)[:40]
    return Response(
        content=md.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Strategic_Account_Plan_{safe_name}_v{run.version}.md"'},
    )


@app.get("/api/v1/accounts/{account_id}/runs/{run_id}/export/crm-json")
async def export_crm_json(
    account_id: str,
    run_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    dummy = WebhookConfig(
        webhook_id="crm-export",
        user_id=user.user_id,
        name="CRM Export",
        channel="crm",
        target_url="export://crm",
        simulate_delivery=True,
        enabled=True,
        created_at=run.created_at,
    )
    return build_channel_payload(dummy, acc, run)


@app.post("/api/v1/accounts/{account_id}/runs/{run_id}/handoff-rfp")
async def handoff_to_rfp(
    account_id: str,
    run_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    suite: SharedSuiteBridge = Depends(get_suite),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    res = suite.handoff_to_rfp_architect(user.user_id, user.access_token, acc, run)
    updated = run.model_copy(
        update={
            "handoff_rfp_project_id": res.rfp_project_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    store.save_run(user.user_id, updated, access_token=user.access_token)
    store.log_audit(
        user.user_id,
        account_id,
        run_id,
        user.email,
        "HANDOFF_TO_RFP_ARCHITECT",
        f"Seeded RFP Project {res.rfp_project_id} (Supabase synced: {res.synced_to_supabase})",
        user.access_token,
    )
    return res.model_dump()


# ==============================================================================
# WEBHOOKS & AUDIT TRAIL
# ==============================================================================
@app.get("/api/v1/webhooks")
async def list_webhooks(
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    return {"webhooks": [w.model_dump() for w in store.list_webhooks(user.user_id)]}


@app.post("/api/v1/webhooks")
async def create_webhook(
    req: WebhookCreateRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    wh = store.create_webhook(user.user_id, req, access_token=user.access_token)
    return {"webhook": wh.model_dump()}


@app.delete("/api/v1/webhooks/{webhook_id}")
async def delete_webhook(
    webhook_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    ok = store.delete_webhook(user.user_id, webhook_id, access_token=user.access_token)
    if not ok:
        raise HTTPException(status_code=404, detail="Webhook not found.")
    return {"deleted": True, "webhook_id": webhook_id}


@app.post("/api/v1/accounts/{account_id}/runs/{run_id}/webhooks/dispatch")
async def manual_dispatch_webhooks(
    account_id: str,
    run_id: str,
    webhook_ids: list[str] | None = None,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    hooks = [w for w in store.list_webhooks(user.user_id) if w.enabled]
    if webhook_ids:
        hooks = [w for w in hooks if w.webhook_id in webhook_ids]
    new_logs = [dispatch_webhook(h, acc, run) for h in hooks]
    updated = run.model_copy(
        update={
            "webhook_deliveries": [*run.webhook_deliveries, *new_logs],
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    store.save_run(user.user_id, updated, access_token=user.access_token)
    store.log_audit(
        user.user_id,
        account_id,
        run_id,
        user.email,
        "WEBHOOK_DISPATCH",
        f"Dispatched {len(new_logs)} webhook(s) manually.",
        user.access_token,
    )
    return {"dispatched": len(new_logs), "deliveries": [d.model_dump() for d in new_logs]}


@app.get("/api/v1/audit-logs")
async def get_audit_logs(
    account_id: str | None = None,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> dict[str, Any]:
    logs = store.list_audit_logs(user.user_id, account_id=account_id, limit=60)
    return {"audit_logs": [l.model_dump() for l in logs]}


# ==============================================================================
# SHARED ENCRYPTED BYOK CREDENTIAL VAULT
# ==============================================================================
@app.get("/api/v1/vault")
async def get_vault_summary(
    user: AuthenticatedUser = Depends(resolve_user),
    vault: CredentialVault = Depends(get_vault),
) -> dict[str, Any]:
    return vault.get_masked_summary(user.user_id, access_token=user.access_token)


@app.post("/api/v1/vault")
async def save_vault(
    req: ByokVaultSaveRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    vault: CredentialVault = Depends(get_vault),
) -> dict[str, Any]:
    if not user.is_authenticated:
        raise HTTPException(
            status_code=401,
            detail="Sign in with Supabase Auth to store personal encrypted BYOK API keys.",
        )
    return vault.save_credentials(
        user_id=user.user_id,
        access_token=user.access_token,
        default_provider=req.default_provider,
        embedding_mode=req.embedding_mode,
        gemini_api_key=req.gemini_api_key,
        openai_api_key=req.openai_api_key,
        openai_base_url=req.openai_base_url,
        gemini_model=req.gemini_model,
        openai_model=req.openai_model,
    )


@app.delete("/api/v1/vault")
async def clear_vault(
    user: AuthenticatedUser = Depends(resolve_user),
    vault: CredentialVault = Depends(get_vault),
) -> dict[str, Any]:
    if not user.is_authenticated:
        raise HTTPException(status_code=401, detail="Authentication required.")
    vault.delete_credentials(user.user_id, access_token=user.access_token)
    return {"cleared": True}
