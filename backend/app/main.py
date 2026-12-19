"""FastAPI v2.0 Application for AccountPilot — Autonomous Enterprise Account Strategy & Automation Suite."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import time
from typing import Any, Callable

from fastapi import Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.core.llm_provider import LiveLLMClient, discover_available_models
from app.core.security import AuthenticatedUser, CredentialVault, resolve_user
from app.models.schemas import (
    AccountCreateRequest,
    AccountUpdateRequest,
    AgentRunRequest,
    AudienceMode,
    AutopilotLaunchRequest,
    ByokVaultSaveRequest,
    CatalogBulkSaveRequest,
    CatalogExtractTextRequest,
    CurrencyCode,
    DealBuilderSaveRequest,
    ExecutionMode,
    HitlDecisionRequest,
    KbSearchRequest,
    OutputLanguage,
    PasteIntelRequest,
    SellerCatalogItemCreate,
    SellerCompanyProfile,
    SellerCompanyResearchRequest,
    SizingOverrideRequest,
    UrlScrapeRequest,
    VaultModelScanRequest,
    WatchlistScanResponse,
    WatchScheduleRequest,
    WebhookConfig,
    WebhookCreateRequest,
    WebSearchRequest,
)
from app.services.account_store import AccountStore
from app.services.agent_graph import (
    build_post_approval_deliverables,
    execute_account_strategy_graph,
    recalculate_run_sizing,
    rebuild_run_commercial_deal,
)
from app.services.auto_profiler import infer_company_profile, research_seller_company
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
from app.services.memory_store import CumulativeMemoryStore
from app.services.pdf_exporter import export_account_brief_markdown, export_account_brief_pdf
from app.services.pptx_exporter import export_pitch_deck_pptx
from app.services.seller_context_store import SellerContextStore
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
    version="3.0.0",
    lifespan=lifespan,
    description=(
        "AccountPilot v3.0 — Autonomous Enterprise Account Strategy Workstation with Corporate KYC Engine, "
        "Interactive Commercial Deal Sizer, 8-Slide Audience-Aware Pitch Studio (.pptx), & Consulting Account Plan PDF."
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


def get_seller_ctx() -> SellerContextStore:
    return SellerContextStore()


def get_memory_store() -> CumulativeMemoryStore:
    return CumulativeMemoryStore()


def get_scheduler() -> WatchlistAutomationEngine:
    return get_automation_engine()


def _is_supabase_live_session(user: AuthenticatedUser) -> bool:
    """Supabase logged-in users run 100% Pure AI ONLY (zero Python template mode!)."""
    return bool(user.is_authenticated and user.access_token)


def _resolve_execution_policy(
    requested_mode: ExecutionMode,
    user: AuthenticatedUser,
    vault: CredentialVault,
) -> tuple[ExecutionMode, bool, dict[str, str]]:
    """Enforce 100% Pure AI (`live_byok`, `strict_live=True`) for Supabase logins; demo-public uses sandbox."""
    if _is_supabase_live_session(user):
        creds = vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
        if not LiveLLMClient().is_live_ready(creds):
            raise HTTPException(
                status_code=400,
                detail="Akun login Supabase menggunakan mode 100% Live AI. Simpan API Key Gemini atau OpenAI Anda terlebih dahulu di menu API Keys.",
            )
        return "live_byok", True, creds

    if requested_mode == "live_byok":
        creds = vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
        if not LiveLLMClient().is_live_ready(creds):
            raise HTTPException(
                status_code=400,
                detail="Mode Live AI memerlukan API Key. Simpan API Key Anda di menu API Keys.",
            )
        return "live_byok", True, creds

    return "free_python", False, {}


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
        "version": "3.0.0",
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
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    profile, prof_status = seller_ctx.get_profile_with_status(user.user_id, user.access_token)
    rate_card, rc_source = seller_ctx.list_effective_rate_card(user.user_id, user.access_token)
    kb_docs, kb_source = seller_ctx.list_company_documents(user.user_id, user.access_token)
    memories, mem_status = mem_store.list_memories(user.user_id, user.access_token, limit=15)
    return {
        "seller_profile": profile.model_dump(),
        "profile_sync_status": prof_status,
        "rate_card_source": rc_source,
        "rate_card_count": len(rate_card),
        "rate_card": rate_card,
        "kb_source": kb_source,
        "kb_count": len(kb_docs),
        "kb_documents": kb_docs,
        "memory_sync_status": mem_status,
        "memories_count": len(memories),
        "memories": memories,
    }


# ==============================================================================
# MY COMPANY WORKSPACE (AI AUTO-RESEARCH + SUPABASE PROFILE + DOCS + CATALOG CRUD)
# ==============================================================================
@app.post("/api/v1/company/auto-research")
async def auto_research_company(
    req: SellerCompanyResearchRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    vault: CredentialVault = Depends(get_vault),
) -> dict[str, Any]:
    """Type your employer/company name -> Live AI + Google Search Grounding fills profile & starter SKUs."""
    creds = vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
    if not LiveLLMClient().is_live_ready(creds):
        raise HTTPException(
            status_code=400,
            detail="Simpan API Key Gemini atau OpenAI Anda terlebih dahulu di menu API Keys untuk memakai AI Auto-Research.",
        )
    try:
        return research_seller_company(
            company_name=req.company_name,
            website_url=req.website_url,
            notes=req.notes,
            user_creds=creds,
        )
    except Exception as exc:
        print(f"[AUTO-RESEARCH 502] {exc}", flush=True)
        raise HTTPException(status_code=502, detail=f"AI Auto-Research gagal: {exc}") from exc


@app.put("/api/v1/company/profile")
async def save_company_profile(
    req: SellerCompanyProfile,
    user: AuthenticatedUser = Depends(resolve_user),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    saved, sync_status = seller_ctx.save_profile(user.user_id, req, access_token=user.access_token)
    if saved.company_name:
        mem_store.record_memory(
            user.user_id,
            "company_update",
            f"Profil perusahaan penjual diperbarui: {saved.company_name} ({saved.business_unit}) — Layanan: {', '.join(saved.core_offerings[:4])}",
            company_name=saved.company_name,
            access_token=user.access_token,
        )
    return {"seller_profile": saved.model_dump(), "profile_sync_status": sync_status}


@app.get("/api/v1/memory")
async def list_ai_memory(
    user: AuthenticatedUser = Depends(resolve_user),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    items, status = mem_store.list_memories(user.user_id, user.access_token, limit=30)
    return {"memories": items, "count": len(items), "sync_status": status}


@app.delete("/api/v1/memory/{memory_id}")
async def delete_ai_memory(
    memory_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    mem_store.delete_memory(user.user_id, memory_id, user.access_token)
    return {"deleted": True, "memory_id": memory_id}


@app.post("/api/v1/company/documents")
async def upload_company_documents(
    files: list[UploadFile] = File(...),
    user: AuthenticatedUser = Depends(resolve_user),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    added = []
    for f in files:
        raw = await f.read()
        doc = seller_ctx.add_company_document(user.user_id, f.filename or "company_doc.pdf", raw, user.access_token)
        added.append(doc)
        mem_store.record_memory(
            user.user_id,
            "company_update",
            f"Dokumen kapabilitas perusahaan diunggah ({doc['filename']}): {doc.get('preview', '')[:220]}",
            access_token=user.access_token,
        )
    docs, src = seller_ctx.list_company_documents(user.user_id, user.access_token)
    return {"added": added, "kb_source": src, "kb_count": len(docs), "kb_documents": docs}


@app.delete("/api/v1/company/documents/{doc_id}")
async def delete_company_document(
    doc_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
) -> dict[str, Any]:
    ok = seller_ctx.delete_company_document(user.user_id, doc_id, user.access_token)
    if not ok:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True, "doc_id": doc_id}


@app.post("/api/v1/company/kb/search")
async def search_company_kb(
    req: KbSearchRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
) -> dict[str, Any]:
    """Test real chunked RAG retrieval across local SQLite + Supabase `public.kb_chunks` (App #1 & #2)."""
    hits = seller_ctx.search_kb_chunks(user.user_id, req.query, access_token=user.access_token, top_k=req.top_k)
    return {"query": req.query, "count": len(hits), "hits": hits}


@app.post("/api/v1/company/catalog")
async def add_company_catalog_item(
    req: SellerCatalogItemCreate,
    user: AuthenticatedUser = Depends(resolve_user),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
) -> dict[str, Any]:
    item = seller_ctx.add_catalog_item(user.user_id, req, user.access_token)
    rc, src = seller_ctx.list_effective_rate_card(user.user_id, user.access_token)
    return {"item": item, "rate_card_source": src, "rate_card_count": len(rc), "rate_card": rc}


@app.post("/api/v1/company/catalog/bulk")
async def add_company_catalog_bulk(
    req: CatalogBulkSaveRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
) -> dict[str, Any]:
    """Save a batch of reviewed/AI-extracted SKUs into local SQLite + Supabase `public.product_catalog`."""
    saved = [seller_ctx.add_catalog_item(user.user_id, item, user.access_token) for item in req.items]
    rc, src = seller_ctx.list_effective_rate_card(user.user_id, user.access_token)
    return {"saved_count": len(saved), "rate_card_source": src, "rate_card_count": len(rc), "rate_card": rc}


@app.post("/api/v1/company/catalog/extract-file")
async def extract_catalog_from_any_file(
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(resolve_user),
    vault: CredentialVault = Depends(get_vault),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
) -> dict[str, Any]:
    """Universal AI Pricing Extractor: upload PDF quotation, Word proposal, Excel BoQ, PPTX, or CSV -> preview SKUs."""
    raw = await file.read()
    creds = vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
    try:
        return await asyncio.to_thread(
            seller_ctx.extract_catalog_items_universal,
            filename=file.filename or "pricelist.pdf",
            raw_bytes=raw,
            user_creds=creds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/v1/company/catalog/extract-text")
async def extract_catalog_from_text(
    req: CatalogExtractTextRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    vault: CredentialVault = Depends(get_vault),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
) -> dict[str, Any]:
    """Universal AI Pricing Extractor: paste raw email/WhatsApp quotation or price table -> preview SKUs."""
    creds = vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
    try:
        return await asyncio.to_thread(
            seller_ctx.extract_catalog_items_universal,
            pasted_text=req.text,
            filename=req.source_name,
            user_creds=creds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/v1/company/catalog/import")
async def import_company_catalog(
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(resolve_user),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
) -> dict[str, Any]:
    raw = await file.read()
    added = seller_ctx.import_catalog_file(user.user_id, file.filename or "catalog.csv", raw, user.access_token)
    rc, src = seller_ctx.list_effective_rate_card(user.user_id, user.access_token)
    return {"imported_count": len(added), "rate_card_source": src, "rate_card_count": len(rc), "rate_card": rc}


@app.delete("/api/v1/company/catalog/{service_id}")
async def delete_company_catalog_item(
    service_id: str,
    user: AuthenticatedUser = Depends(resolve_user),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
) -> dict[str, Any]:
    seller_ctx.delete_catalog_item(user.user_id, service_id, user.access_token)
    return {"deleted": True, "service_id": service_id}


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
    seller_ctx: SellerContextStore,
    mem_store: CumulativeMemoryStore,
    progress_cb: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    def _emit(step: str, status: str, message: str, detail: str = "") -> None:
        if progress_cb:
            progress_cb({"step": step, "status": status, "message": message, "detail": detail})

    effective_mode, strict_live, user_creds = _resolve_execution_policy(execution_mode, user, vault)

    # Step 1: Fast local intake scaffold (Agent 1 runs Live AI + Google Search Grounding inside the graph — zero duplicate LLM calls!)
    _emit("intake", "running", f"Menyiapkan workspace & mengumpulkan berita/OSINT untuk {target_prompt}...")
    profile = infer_company_profile(
        target_prompt=target_prompt,
        notes=notes,
        execution_mode="free_python",
        user_creds=None,
        output_language=output_language,
    )

    # Step 2: Create account workspace automatically (safely bounded for rich Vertex/Gemini outputs)
    acc = store.create_account(
        user_id=user.user_id,
        req=AccountCreateRequest(
            company_name=(profile.company_name or target_prompt).strip()[:190],
            industry=(profile.inferred_industry or "Enterprise").strip()[:150],
            website_url=website_url.strip()[:290],
            objective=(profile.recommended_wedge or "").strip()[:580],
            incumbent_competitor=(profile.likely_incumbent or "").strip()[:380],
            output_language=output_language,
            currency=currency,
            watchlist_enabled=watch_interval_hours > 0,
            notes=notes.strip()[:5800],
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
    _emit("intake", "done", f"Workspace dibuat & {added_count} sinyal awal diindeks", detail=acc.company_name)

    # Step 4: Execute Full LangGraph Multi-Agent Pipeline -> Account Plan + 8-Slide Consulting Deck
    signals = store.list_signals(user.user_id, acc.account_id)
    rate_card, _ = seller_ctx.list_effective_rate_card(user.user_id, user.access_token)
    kb_docs, _ = seller_ctx.list_company_documents(user.user_id, user.access_token)
    seller_profile = seller_ctx.get_profile(user.user_id, user.access_token)
    rag_query = f"{acc.company_name} {acc.industry} {acc.objective} {notes}"
    seller_docs_ctx = seller_ctx.get_company_docs_prompt_context(
        user.user_id,
        query=rag_query,
        access_token=user.access_token,
        top_k=8,
    )
    if notes.strip() and len(notes.strip()) >= 10:
        mem_store.record_memory(
            user.user_id,
            "field_intel",
            f"Konteks awal {acc.company_name}: {notes.strip()[:300]}",
            account_id=acc.account_id,
            company_name=acc.company_name,
            industry=acc.industry,
            access_token=user.access_token,
        )
    db_mem_ctx, mem_sources = mem_store.build_unified_db_context(
        user_id=user.user_id,
        account_id=acc.account_id,
        company_name=acc.company_name,
        industry=acc.industry,
        access_token=user.access_token,
    )
    version = store.next_run_version(user.user_id, acc.account_id)

    try:
        run_state = await asyncio.to_thread(
            execute_account_strategy_graph,
            account=acc,
            signals=signals,
            rate_card=rate_card,
            kb_docs=kb_docs,
            version=version,
            execution_mode=effective_mode,
            user_creds=user_creds,
            output_language=output_language,
            currency=currency,
            incumbent_competitor=profile.likely_incumbent,
            focus_objective=profile.recommended_wedge,
            field_intel_notes=[notes.strip()] if notes.strip() else [],
            seller_profile=seller_profile,
            seller_docs_context=seller_docs_ctx,
            db_memory_context=db_mem_ctx,
            memory_sources_used=mem_sources,
            strict_live=strict_live,
            progress_cb=progress_cb,
        )
    except RuntimeError as exc:
        print(f"[AUTOPILOT 502] {exc}", flush=True)
        raise HTTPException(status_code=502, detail=f"Live AI Error: {exc}") from exc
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
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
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
        seller_ctx=seller_ctx,
        mem_store=mem_store,
    )


@app.post("/api/v1/autopilot/launch-stream")
async def autopilot_launch_stream(
    req: AutopilotLaunchRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    vault: CredentialVault = Depends(get_vault),
    suite: SharedSuiteBridge = Depends(get_suite),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> StreamingResponse:
    """Real-Time SSE stream of authentic per-agent backend progress during 1-Box Auto-Pilot Launch."""
    _resolve_execution_policy(req.execution_mode, user, vault)

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
    started_ts = time.perf_counter()

    def _push(evt: dict[str, Any]) -> None:
        loop.call_soon_threadsafe(
            queue.put_nowait,
            {"type": "progress", "elapsed_s": round(time.perf_counter() - started_ts, 1), **evt},
        )

    async def _worker() -> None:
        try:
            result = await _execute_autopilot_pipeline(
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
                seller_ctx=seller_ctx,
                mem_store=mem_store,
                progress_cb=_push,
            )
            await queue.put({"type": "complete", "elapsed_s": round(time.perf_counter() - started_ts, 1), "payload": result})
        except HTTPException as exc:
            await queue.put({"type": "error", "message": str(exc.detail)})
        except Exception as exc:
            await queue.put({"type": "error", "message": str(exc)})
        finally:
            await queue.put(None)

    async def _event_gen():
        task = asyncio.create_task(_worker())
        try:
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=3.0)
                except asyncio.TimeoutError:
                    yield f"data: {json.dumps({'type': 'heartbeat', 'elapsed_s': round(time.perf_counter() - started_ts, 1)})}\n\n"
                    continue
                if item is None:
                    break
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        _event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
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
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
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
        seller_ctx=seller_ctx,
        mem_store=mem_store,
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
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    ok = store.delete_account(user.user_id, account_id, access_token=user.access_token)
    if not ok:
        raise HTTPException(status_code=404, detail="Target account not found.")
    scheduler.delete_rule(user.user_id, account_id)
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
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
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
    if inserted:
        mem_store.record_memory(
            user.user_id,
            "document_insight",
            f"Dokumen klien ({', '.join(file_names)}) diunggah untuk {acc.company_name}: {inserted[0].excerpt[:260]}",
            account_id=account_id,
            company_name=acc.company_name,
            industry=acc.industry,
            access_token=user.access_token,
        )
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
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    parsed = parse_pasted_intel(req.title, req.content, account_id, source_type=req.source_type)
    inserted, new_count = store.add_signals(user.user_id, account_id, parsed, access_token=user.access_token)
    mem_store.record_memory(
        user.user_id,
        "field_intel",
        f"Catatan lapangan {acc.company_name} ({req.title}): {req.content.strip()[:280]}",
        account_id=account_id,
        company_name=acc.company_name,
        industry=acc.industry,
        access_token=user.access_token,
    )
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
    store: AccountStore = Depends(get_store),
    scheduler: WatchlistAutomationEngine = Depends(get_scheduler),
) -> dict[str, Any]:
    valid_ids = {a.account_id for a in store.list_accounts(user.user_id)}
    rules = scheduler.list_rules(user.user_id, valid_account_ids=valid_ids)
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
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")

    effective_mode, strict_live, user_creds = _resolve_execution_policy(req.execution_mode, user, vault)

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
        mem_store.record_memory(
            user.user_id,
            "field_intel",
            f"Arahan pre-run {acc.company_name}: {req.field_intel_override.strip()[:280]}",
            account_id=account_id,
            company_name=acc.company_name,
            industry=acc.industry,
            access_token=user.access_token,
        )
        signals = store.list_signals(user.user_id, account_id)

    rate_card, _ = seller_ctx.list_effective_rate_card(user.user_id, user.access_token)
    kb_docs, _ = seller_ctx.list_company_documents(user.user_id, user.access_token)
    seller_profile = seller_ctx.get_profile(user.user_id, user.access_token)
    seller_docs_ctx = seller_ctx.get_company_docs_prompt_context(user.user_id)
    db_mem_ctx, mem_sources = mem_store.build_unified_db_context(
        user_id=user.user_id,
        account_id=account_id,
        company_name=acc.company_name,
        industry=acc.industry,
        access_token=user.access_token,
    )
    version = store.next_run_version(user.user_id, account_id)

    try:
        run_state = await asyncio.to_thread(
            execute_account_strategy_graph,
            account=acc,
            signals=signals,
            rate_card=rate_card,
            kb_docs=kb_docs,
            version=version,
            execution_mode=effective_mode,
            user_creds=user_creds,
            output_language=req.output_language or acc.output_language,
            currency=req.currency or acc.currency,
            incumbent_competitor=req.incumbent_competitor or acc.incumbent_competitor,
            focus_objective=req.focus_objective or acc.objective,
            field_intel_notes=field_notes,
            seller_profile=seller_profile,
            seller_docs_context=seller_docs_ctx,
            db_memory_context=db_mem_ctx,
            memory_sources_used=mem_sources,
            strict_live=strict_live,
        )
    except RuntimeError as exc:
        print(f"[AUTOPILOT 502] {exc}", flush=True)
        raise HTTPException(status_code=502, detail=f"Live AI Error: {exc}") from exc
    store.save_run(user.user_id, run_state, access_token=user.access_token)
    store.clear_delta_flags(user.user_id, account_id)
    store.log_audit(
        user.user_id,
        account_id,
        run_state.run_id,
        "langgraph-agent",
        "AGENT_RUN_WAITING_APPROVAL",
        f"Run v{version} ({effective_mode}) reached HITL Gate · Readiness {run_state.readiness_score}/100 · Engine: {run_state.llm_provider_used}",
        user.access_token,
    )
    return {
        "run": run_state.model_dump(),
        "account": store.get_account(user.user_id, account_id).model_dump(),  # type: ignore[union-attr]
    }


@app.post("/api/v1/accounts/{account_id}/agent/run-stream")
async def run_agent_workflow_stream(
    account_id: str,
    req: AgentRunRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    vault: CredentialVault = Depends(get_vault),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> StreamingResponse:
    """Real-Time SSE stream of authentic per-agent backend progress when clicking Run / Re-run."""
    acc = store.get_account(user.user_id, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found.")
    effective_mode, strict_live, user_creds = _resolve_execution_policy(req.execution_mode, user, vault)

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
    started_ts = time.perf_counter()

    def _push(evt: dict[str, Any]) -> None:
        loop.call_soon_threadsafe(
            queue.put_nowait,
            {"type": "progress", "elapsed_s": round(time.perf_counter() - started_ts, 1), **evt},
        )

    async def _worker() -> None:
        try:
            signals = store.list_signals(user.user_id, account_id)
            if req.auto_osint and len(signals) == 0:
                _push({"step": "intake", "status": "running", "message": f"Mengumpulkan sinyal OSINT awal untuk {acc.company_name}...", "detail": ""})
                found, _ = await asyncio.to_thread(harvest_web_and_news, acc.company_name, acc.industry, account_id, max_results=5)
                store.add_signals(user.user_id, account_id, found, access_token=user.access_token)
                signals = store.list_signals(user.user_id, account_id)

            field_notes: list[str] = []
            if req.field_intel_override.strip():
                field_notes.append(req.field_intel_override.strip())
                injected = parse_pasted_intel("Field Intel (Pre-Run Guidance)", req.field_intel_override.strip(), account_id, source_type="field_intel")
                store.add_signals(user.user_id, account_id, injected, access_token=user.access_token)
                mem_store.record_memory(
                    user.user_id,
                    "field_intel",
                    f"Arahan pre-run {acc.company_name}: {req.field_intel_override.strip()[:280]}",
                    account_id=account_id,
                    company_name=acc.company_name,
                    industry=acc.industry,
                    access_token=user.access_token,
                )
                signals = store.list_signals(user.user_id, account_id)

            rate_card, _ = seller_ctx.list_effective_rate_card(user.user_id, user.access_token)
            kb_docs, _ = seller_ctx.list_company_documents(user.user_id, user.access_token)
            seller_profile = seller_ctx.get_profile(user.user_id, user.access_token)
            seller_docs_ctx = seller_ctx.get_company_docs_prompt_context(
                user.user_id,
                query=f"{acc.company_name} {acc.industry} {req.focus_objective or acc.objective}",
                access_token=user.access_token,
                top_k=8,
            )
            db_mem_ctx, mem_sources = mem_store.build_unified_db_context(
                user_id=user.user_id,
                account_id=account_id,
                company_name=acc.company_name,
                industry=acc.industry,
                access_token=user.access_token,
            )
            version = store.next_run_version(user.user_id, account_id)
            run_state = await asyncio.to_thread(
                execute_account_strategy_graph,
                account=acc,
                signals=signals,
                rate_card=rate_card,
                kb_docs=kb_docs,
                version=version,
                execution_mode=effective_mode,
                user_creds=user_creds,
                output_language=req.output_language or acc.output_language,
                currency=req.currency or acc.currency,
                incumbent_competitor=req.incumbent_competitor or acc.incumbent_competitor,
                focus_objective=req.focus_objective or acc.objective,
                field_intel_notes=field_notes,
                seller_profile=seller_profile,
                seller_docs_context=seller_docs_ctx,
                db_memory_context=db_mem_ctx,
                memory_sources_used=mem_sources,
                strict_live=strict_live,
                progress_cb=_push,
            )
            store.save_run(user.user_id, run_state, access_token=user.access_token)
            store.clear_delta_flags(user.user_id, account_id)
            store.log_audit(
                user.user_id,
                account_id,
                run_state.run_id,
                "langgraph-agent",
                "AGENT_RUN_WAITING_APPROVAL",
                f"Run v{version} ({effective_mode}) reached HITL Gate · Readiness {run_state.readiness_score}/100 · Engine: {run_state.llm_provider_used}",
                user.access_token,
            )
            hydrated = store.get_account(user.user_id, account_id)
            await queue.put(
                {
                    "type": "complete",
                    "elapsed_s": round(time.perf_counter() - started_ts, 1),
                    "payload": {
                        "run": run_state.model_dump(),
                        "account": hydrated.model_dump() if hydrated else acc.model_dump(),
                    },
                }
            )
        except Exception as exc:
            await queue.put({"type": "error", "message": str(exc)})
        finally:
            await queue.put(None)

    async def _event_gen():
        task = asyncio.create_task(_worker())
        try:
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=3.0)
                except asyncio.TimeoutError:
                    yield f"data: {json.dumps({'type': 'heartbeat', 'elapsed_s': round(time.perf_counter() - started_ts, 1)})}\n\n"
                    continue
                if item is None:
                    break
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        _event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/v1/accounts/{account_id}/agent/runs/{run_id}/hitl")
async def hitl_decision(
    account_id: str,
    run_id: str,
    req: HitlDecisionRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    vault: CredentialVault = Depends(get_vault),
    suite: SharedSuiteBridge = Depends(get_suite),
    seller_ctx: SellerContextStore = Depends(get_seller_ctx),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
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

        effective_mode, strict_live, user_creds = _resolve_execution_policy(run.execution_mode, user, vault)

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
        mem_store.record_memory(
            user.user_id,
            "field_intel",
            f"Revisi strategi {acc.company_name}: {intel_text[:320]}",
            account_id=account_id,
            company_name=acc.company_name,
            industry=acc.industry,
            access_token=user.access_token,
        )
        signals = store.list_signals(user.user_id, account_id)

        rate_card, _ = seller_ctx.list_effective_rate_card(user.user_id, user.access_token)
        kb_docs, _ = seller_ctx.list_company_documents(user.user_id, user.access_token)
        seller_profile = seller_ctx.get_profile(user.user_id, user.access_token)
        seller_docs_ctx = seller_ctx.get_company_docs_prompt_context(
            user.user_id,
            query=f"{acc.company_name} {acc.industry} {acc.objective} {intel_text}",
            access_token=user.access_token,
        )
        db_mem_ctx, mem_sources = mem_store.build_unified_db_context(
            user_id=user.user_id,
            account_id=account_id,
            company_name=acc.company_name,
            industry=acc.industry,
            access_token=user.access_token,
        )
        next_version = store.next_run_version(user.user_id, account_id)
        combined_notes = [*run.field_intel_notes, intel_text]

        try:
            new_run = await asyncio.to_thread(
                execute_account_strategy_graph,
                account=acc,
                signals=signals,
                rate_card=rate_card,
                kb_docs=kb_docs,
                version=next_version,
                execution_mode=effective_mode,
                user_creds=user_creds,
                output_language=run.output_language,
                currency=run.currency,
                incumbent_competitor=acc.incumbent_competitor,
                focus_objective=acc.objective,
                field_intel_notes=combined_notes,
                seller_profile=seller_profile,
                seller_docs_context=seller_docs_ctx,
                db_memory_context=db_mem_ctx,
                memory_sources_used=mem_sources,
                strict_live=strict_live,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=f"Live AI Error: {exc}") from exc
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
    top_pillars = ", ".join(f"{o.solution_name} ({o.unit_count:g} {o.unit_label})" for o in final_run.whitespace_opportunities[:3])
    mem_store.record_memory(
        user.user_id,
        "approved_strategy",
        f"Strategi {acc.company_name} ({acc.industry}) DISETUJUI: Total Rp {final_run.total_opportunity_idr/1e9:.2f} Miliar | Pilar: {top_pillars}. {req.reviewer_note or ''}".strip(),
        account_id=account_id,
        company_name=acc.company_name,
        industry=acc.industry,
        detail={"total_idr": final_run.total_opportunity_idr, "version": final_run.version},
        access_token=user.access_token,
    )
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
# INTERACTIVE COMMERCIAL DEAL SIZER (v4.0) & EXPORTS (PPTX, PDF, ICS, MD, CRM)
# ==============================================================================
@app.patch("/api/v1/accounts/{account_id}/runs/{run_id}/sizing")
async def update_run_sizing(
    account_id: str,
    run_id: str,
    req: SizingOverrideRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    """Adjust unit quantities / unit rates live, persist recalculated 3-Yr totals, & teach AI memory."""
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")

    updated_run = recalculate_run_sizing(run, req.items)
    store.save_run(user.user_id, updated_run, access_token=user.access_token)
    changed_desc = "; ".join(
        f"{updated_run.whitespace_opportunities[it.index].solution_name}: {updated_run.whitespace_opportunities[it.index].unit_count:g} {updated_run.whitespace_opportunities[it.index].unit_label}, "
        f"OTC Rp {updated_run.whitespace_opportunities[it.index].unit_otc_idr:,.0f}, MRC Rp {updated_run.whitespace_opportunities[it.index].unit_monthly_idr:,.0f}/bln"
        for it in req.items
        if 0 <= it.index < len(updated_run.whitespace_opportunities)
    )
    mem_store.record_memory(
        user.user_id,
        "sizing_correction",
        f"Koreksi Deal Sizer {acc.company_name} ({acc.industry}): {changed_desc} -> Total baru Rp {updated_run.total_opportunity_idr/1e9:.2f} Miliar",
        account_id=account_id,
        company_name=acc.company_name,
        industry=acc.industry,
        detail={"total_idr": updated_run.total_opportunity_idr},
        access_token=user.access_token,
    )
    store.log_audit(
        user.user_id,
        account_id,
        run_id,
        user.email,
        "COMMERCIAL_SIZING_ADJUSTED",
        f"Adjusted {len(req.items)} treatment pillar(s) -> Updated 3-Yr Opportunity: IDR {updated_run.total_opportunity_idr:,.0f}",
        user.access_token,
    )
    hydrated_acc = store.get_account(user.user_id, account_id)
    return {
        "run": updated_run.model_dump(),
        "account": hydrated_acc.model_dump() if hydrated_acc else acc.model_dump(),
    }


@app.put("/api/v1/accounts/{account_id}/runs/{run_id}/deal-builder")
async def save_commercial_deal_builder(
    account_id: str,
    run_id: str,
    req: DealBuilderSaveRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
    mem_store: CumulativeMemoryStore = Depends(get_memory_store),
) -> dict[str, Any]:
    """Full Commercial Deal Builder: change contract months (12-60+), add from catalog/custom, remove lines, & teach AI memory."""
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")

    updated_run = rebuild_run_commercial_deal(run, req.contract_months, req.items)
    store.save_run(user.user_id, updated_run, access_token=user.access_token)
    yrs = f"{req.contract_months // 12} thn" if req.contract_months % 12 == 0 else f"{req.contract_months} bln"
    items_desc = "; ".join(
        f"{o.solution_name} ({o.unit_count:g} {o.unit_label}, OTC Rp {o.unit_otc_idr:,.0f}, MRC Rp {o.unit_monthly_idr:,.0f}/bln)"
        for o in updated_run.whitespace_opportunities[:5]
    )
    mem_store.record_memory(
        user.user_id,
        "sizing_correction",
        f"Commercial Deal Builder {acc.company_name} ({yrs}, {len(updated_run.whitespace_opportunities)} item): {items_desc} -> Total Rp {updated_run.total_opportunity_idr/1e9:.2f} Miliar",
        account_id=account_id,
        company_name=acc.company_name,
        industry=acc.industry,
        detail={"contract_months": req.contract_months, "total_idr": updated_run.total_opportunity_idr},
        access_token=user.access_token,
    )
    store.log_audit(
        user.user_id,
        account_id,
        run_id,
        user.email,
        "DEAL_BUILDER_SAVED",
        f"Updated Deal Builder ({req.contract_months}m, {len(req.items)} items) -> Total IDR {updated_run.total_opportunity_idr:,.0f}",
        user.access_token,
    )
    hydrated_acc = store.get_account(user.user_id, account_id)
    return {
        "run": updated_run.model_dump(),
        "account": hydrated_acc.model_dump() if hydrated_acc else acc.model_dump(),
    }


@app.get("/api/v1/accounts/{account_id}/runs/{run_id}/export/pptx")
async def export_pptx(
    account_id: str,
    run_id: str,
    audience: AudienceMode = "client",
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> Response:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    data = export_pitch_deck_pptx(acc, run, audience=audience)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in acc.company_name)[:40]
    suffix = "ClientPitch" if audience == "client" else "InternalDealDesk"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="Executive_PitchDeck_{safe_name}_{suffix}_v{run.version}.pptx"'},
    )


@app.get("/api/v1/accounts/{account_id}/runs/{run_id}/export/pdf")
async def export_pdf(
    account_id: str,
    run_id: str,
    audience: AudienceMode = "internal",
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> Response:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    data = export_account_brief_pdf(acc, run, audience=audience)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in acc.company_name)[:40]
    suffix = "Internal" if audience == "internal" else "Client"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Strategic_Account_Plan_{safe_name}_{suffix}_v{run.version}.pdf"'},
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
    audience: AudienceMode = "internal",
    user: AuthenticatedUser = Depends(resolve_user),
    store: AccountStore = Depends(get_store),
) -> Response:
    acc = store.get_account(user.user_id, account_id)
    run = store.get_run(user.user_id, run_id)
    if not acc or not run or run.account_id != account_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    md = export_account_brief_markdown(acc, run, audience=audience)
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
    try:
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
            vertex_service_account_json=req.vertex_service_account_json,
            vertex_project_id=req.vertex_project_id,
            vertex_location=req.vertex_location,
            vertex_model=req.vertex_model,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/vault/models")
async def scan_vault_models(
    req: VaultModelScanRequest,
    user: AuthenticatedUser = Depends(resolve_user),
    vault: CredentialVault = Depends(get_vault),
) -> dict[str, Any]:
    """Scan live available chat models directly from Gemini, Google Cloud Vertex AI, or OpenAI-compatible provider."""
    if not user.is_authenticated:
        raise HTTPException(
            status_code=401,
            detail="Sign in with Supabase Auth to scan models with your personal credentials.",
        )

    creds = vault.get_decrypted_credentials(user.user_id, access_token=user.access_token)
    if req.provider == "vertex":
        eff_sa = (req.vertex_service_account_json or "").strip() or creds.get("vertex_service_account_json", "")
        eff_proj = (req.vertex_project_id or "").strip() or creds.get("vertex_project_id", "")
        eff_loc = (req.vertex_location or "").strip() or creds.get("vertex_location", "global")
        if not eff_sa:
            raise HTTPException(
                status_code=400,
                detail="Upload atau paste Service Account JSON dari Google Cloud terlebih dahulu sebelum scan model.",
            )
        try:
            models = discover_available_models(
                "vertex",
                "",
                vertex_service_account_json=eff_sa,
                vertex_project_id=eff_proj,
                vertex_location=eff_loc,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"provider": "vertex", "count": len(models), "models": models}

    if req.provider == "gemini":
        effective_key = (req.api_key or "").strip() or creds.get("gemini_api_key", "")
        effective_base = ""
    else:
        effective_key = (req.api_key or "").strip() or creds.get("openai_api_key", "")
        effective_base = (req.openai_base_url or "").strip() or creds.get("openai_base_url") or "https://api.openai.com/v1"

    if not effective_key:
        raise HTTPException(
            status_code=400,
            detail="Paste an API key first (or save one in your Vault) before scanning available models.",
        )

    try:
        models = discover_available_models(req.provider, effective_key, effective_base)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "provider": req.provider,
        "count": len(models),
        "models": models,
    }


@app.delete("/api/v1/vault")
async def clear_vault(
    user: AuthenticatedUser = Depends(resolve_user),
    vault: CredentialVault = Depends(get_vault),
) -> dict[str, Any]:
    if not user.is_authenticated:
        raise HTTPException(status_code=401, detail="Authentication required.")
    vault.delete_credentials(user.user_id, access_token=user.access_token)
    return {"cleared": True}
