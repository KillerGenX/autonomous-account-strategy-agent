"""Comprehensive Pytest Suite for AccountPilot Autonomous Account Strategy Agent."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.llm_provider import _extract_gemini_text
from app.core.pii_guardrail import sanitize_pii
from app.main import app, get_memory_store, get_seller_ctx, get_store, get_vault
from app.core.security import CredentialVault
from app.services.account_store import AccountStore
from app.services.intelligence_harvester import _is_low_signal_boilerplate, _is_safe_public_url
from app.services.memory_store import CumulativeMemoryStore
from app.services.seller_context_store import SellerContextStore


@pytest.fixture()
def client(tmp_path: Path):
    test_db = tmp_path / "test_agent.db"
    store = AccountStore(db_path=test_db)
    vault = CredentialVault(db_path=test_db)
    seller_ctx = SellerContextStore(db_path=test_db)
    mem_store = CumulativeMemoryStore(db_path=test_db)
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_vault] = lambda: vault
    app.dependency_overrides[get_seller_ctx] = lambda: seller_ctx
    app.dependency_overrides[get_memory_store] = lambda: mem_store
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_and_demo_mode_seeding(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["orchestrator"] == "langgraph-stategraph"
    assert res.json()["user"]["mode"] == "demo_sandbox"

    # Demo public starts with 2 seeded synthetic accounts
    accs = client.get("/api/v1/accounts").json()["accounts"]
    assert len(accs) == 2
    assert any("Bank Nusantara" in a["company_name"] for a in accs)


def test_authenticated_user_starts_empty_and_isolated(client: TestClient):
    headers_a = {"X-Workspace-User": "architect-alice"}
    headers_b = {"X-Workspace-User": "architect-bob"}

    # Authenticated users NEVER receive demo seed accounts
    assert client.get("/api/v1/accounts", headers=headers_a).json()["accounts"] == []

    # Alice creates an account; Bob cannot see it
    created = client.post(
        "/api/v1/accounts",
        headers=headers_a,
        json={
            "company_name": "PT Logistik Maritim Nusantara",
            "industry": "Logistics & Supply Chain",
            "objective": "SD-WAN 40 Gudang & Sovereign IoT Platform",
            "incumbent_competitor": "Legacy ISP",
        },
    )
    assert created.status_code == 200
    aid = created.json()["account"]["account_id"]

    assert len(client.get("/api/v1/accounts", headers=headers_a).json()["accounts"]) == 1
    assert client.get("/api/v1/accounts", headers=headers_b).json()["accounts"] == []
    assert client.get(f"/api/v1/accounts/{aid}", headers=headers_b).status_code == 404


def test_pii_guardrail_npwp_and_email_and_phone():
    sample = "Hubungi cfo@bank.co.id atau +62 812-3456-7890, NPWP 01.234.567.8-901.000, server 10.20.30.40."
    result = sanitize_pii(sample)
    assert "[REDACTED_EMAIL]" in result.sanitized_text
    assert "[REDACTED_TAX_OR_NATIONAL_ID]" in result.sanitized_text
    assert "[REDACTED_IPV4]" in result.sanitized_text
    assert "[REDACTED_PHONE]" in result.sanitized_text
    assert result.redacted_counts["TAX_OR_NATIONAL_ID"] == 1
    assert result.redacted_counts["PHONE"] == 1


def test_ssrf_url_guardrail():
    ok, _ = _is_safe_public_url("http://127.0.0.1:8000/admin")
    assert not ok
    ok2, _ = _is_safe_public_url("http://localhost:3000")
    assert not ok2
    ok3, _ = _is_safe_public_url("ftp://example.com/file")
    assert not ok3


def test_full_langgraph_self_critique_hitl_revise_approve_and_exports(client: TestClient):
    # Pick first demo account
    accs = client.get("/api/v1/accounts").json()["accounts"]
    aid = accs[0]["account_id"]

    # 1. Paste additional intelligence
    paste = client.post(
        f"/api/v1/accounts/{aid}/signals/paste",
        json={
            "title": "Executive Meeting Memo",
            "content": "CIO menargetkan migrasi 60 cabang ke SD-WAN dalam 2 kuartal dan kepatuhan UU PDP sebelum Q4.",
            "source_type": "field_intel",
        },
    )
    assert paste.status_code == 200
    assert paste.json()["new_count"] == 1

    # 2. Upload TXT intelligence document
    files = [("files", ("annual_notes.txt", io.BytesIO(b"Laporan Tahunan: Investasi Cloud & SOC 24x7 meningkat 35% demi kepatuhan POJK dan ketahanan operasional."), "text/plain"))]
    up = client.post(f"/api/v1/accounts/{aid}/signals/upload", files=files)
    assert up.status_code == 200
    assert up.json()["new_count"] >= 1

    # 3. Execute LangGraph Phase 1 -> pauses at WAITING_APPROVAL with self-critique revision!
    run_res = client.post(
        f"/api/v1/accounts/{aid}/agent/run",
        json={"execution_mode": "free_python", "output_language": "id", "currency": "IDR"},
    )
    assert run_res.status_code == 200
    run_v1 = run_res.json()["run"]
    assert run_v1["status"] == "WAITING_APPROVAL"
    assert run_v1["version"] == 1
    assert run_v1["revision_count"] >= 1  # Self-critique loop triggered!
    assert len(run_v1["pitch_slides"]) == 8
    assert run_v1["pitch_slides"][1]["layout"] == "kyc"
    assert run_v1["kyc_profile"] is not None
    assert run_v1["kyc_profile"]["kyc_credit_risk"] in ("Low Risk", "Moderate Risk", "High Scrutiny")
    assert run_v1["meddpicc"]["overall_score"] >= 60
    assert run_v1["battlecard"]["incumbent_name"] != ""
    assert any(t["node_id"] == "hitl_gate" and t["status"] == "waiting" for t in run_v1["node_traces"])

    # 4. HITL Decision: Inject Field Intel & Re-Run -> creates version 2!
    rev_res = client.post(
        f"/api/v1/accounts/{aid}/agent/runs/{run_v1['run_id']}/hitl",
        json={
            "decision": "revise",
            "field_intel_injection": "CFO baru instruksikan 100% skema OpEx anti-CapEx dan kontrak incumbent habis Q3.",
        },
    )
    assert rev_res.status_code == 200
    run_v2 = rev_res.json()["run"]
    assert run_v2["version"] == 2
    assert run_v2["status"] == "WAITING_APPROVAL"
    assert len(run_v2["field_intel_notes"]) == 1
    assert any("OpEx" in o["billing_model"] for o in run_v2["whitespace_opportunities"])

    # 5. HITL Decision: Approve & Dispatch Webhooks -> COMPLETED!
    app_res = client.post(
        f"/api/v1/accounts/{aid}/agent/runs/{run_v2['run_id']}/hitl",
        json={"decision": "approve", "reviewer_note": "Siap pitching ke CIO minggu depan.", "dispatch_webhooks": True},
    )
    assert app_res.status_code == 200
    final_run = app_res.json()["run"]
    assert final_run["status"] == "COMPLETED"
    assert final_run["outbound_sequence"] is not None
    assert len(final_run["discovery_playbook"]) >= 4
    assert len(final_run["webhook_deliveries"]) >= 2  # Demo seeded Slack + CRM webhooks fired!
    assert all(d["status"] == "simulated_ok" for d in final_run["webhook_deliveries"])

    # 6. Export PPTX, PDF, Markdown, CRM JSON
    pptx_resp = client.get(f"/api/v1/accounts/{aid}/runs/{final_run['run_id']}/export/pptx")
    assert pptx_resp.status_code == 200
    assert pptx_resp.content[:2] == b"PK"  # Valid OOXML zip

    pdf_resp = client.get(f"/api/v1/accounts/{aid}/runs/{final_run['run_id']}/export/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"

    md_resp = client.get(f"/api/v1/accounts/{aid}/runs/{final_run['run_id']}/export/markdown")
    assert md_resp.status_code == 200
    assert "Enterprise Strategic Account Plan" in md_resp.text

    crm_resp = client.get(f"/api/v1/accounts/{aid}/runs/{final_run['run_id']}/export/crm-json")
    assert crm_resp.status_code == 200
    assert crm_resp.json()["event"] == "enterprise_account.strategy_approved"

    # 7. Cross-App Handoff Bridge to App #1 (Enterprise RFP Architect)
    handoff = client.post(f"/api/v1/accounts/{aid}/runs/{final_run['run_id']}/handoff-rfp")
    assert handoff.status_code == 200
    assert handoff.json()["target_table"] == "public.rfp_projects"
    assert handoff.json()["rfp_project_id"].startswith("rfp-handoff-")


def test_byok_vault_requires_auth_and_encrypts(client: TestClient):
    # Demo public cannot save personal keys
    unauth = client.post("/api/v1/vault", json={"gemini_api_key": "AIzaSyTest123456789"})
    assert unauth.status_code == 401

    # Authenticated user can store and mask key
    headers = {"X-Workspace-User": "architect-secure"}
    saved = client.post(
        "/api/v1/vault",
        headers=headers,
        json={"default_provider": "gemini", "gemini_api_key": "AIzaSyTest123456789"},
    )
    assert saved.status_code == 200
    body = saved.json()
    assert body["has_gemini_key"] is True
    assert "AIzaSyTest123456789" not in str(body)
    assert body["gemini_key_masked"].startswith("AIza")

    # Model scan endpoint enforces auth and SSRF guardrails on custom Base URL
    unauth_scan = client.post("/api/v1/vault/models", json={"provider": "gemini", "api_key": "fake"})
    assert unauth_scan.status_code == 401
    ssrf_scan = client.post(
        "/api/v1/vault/models",
        headers=headers,
        json={"provider": "openai", "api_key": "sk-test", "openai_base_url": "http://127.0.0.1:8000/v1"},
    )
    assert ssrf_scan.status_code == 400
    assert "Blocked Base URL" in ssrf_scan.json()["detail"]

    # Google Cloud Vertex AI Service Account JSON validation + AES-256 encryption + zero private key leakage
    bad_sa = client.post(
        "/api/v1/vault",
        headers=headers,
        json={"default_provider": "vertex", "vertex_service_account_json": "not-json"},
    )
    assert bad_sa.status_code == 400

    synthetic_sa = (
        '{"type":"service_account","project_id":"demo-gcp-proj-123",'
        '"client_email":"vertex-bot@demo-gcp-proj-123.iam.gserviceaccount.com",'
        '"private_key":"-----BEGIN PRIVATE KEY-----\\nSYNTHETIC_TEST_KEY\\n-----END PRIVATE KEY-----\\n"}'
    )
    saved_v = client.post(
        "/api/v1/vault",
        headers=headers,
        json={
            "default_provider": "vertex",
            "vertex_service_account_json": synthetic_sa,
            "vertex_location": "global",
            "vertex_model": "gemini-2.5-flash",
        },
    )
    assert saved_v.status_code == 200
    vb = saved_v.json()
    assert vb["has_vertex_key"] is True
    assert vb["vertex_project_id"] == "demo-gcp-proj-123"
    assert vb["vertex_service_account_email"] == "vertex-bot@demo-gcp-proj-123.iam.gserviceaccount.com"
    assert "SYNTHETIC_TEST_KEY" not in str(vb)
    assert "BEGIN PRIVATE KEY" not in str(vb)


def test_distinct_accounts_produce_distinct_sizing_pillars_and_readiness(client: TestClient):
    headers = {"X-Workspace-User": "architect-sizing-test"}

    # Account A: Manufacturing Private LTE with richer signals
    a1 = client.post(
        "/api/v1/accounts",
        headers=headers,
        json={
            "company_name": "April Asia",
            "industry": "Manufacturing & Automotive",
            "objective": "Private LTE",
            "incumbent_competitor": "Legacy Wi-Fi & Radio Vendor",
        },
    ).json()["account"]["account_id"]

    for i in range(4):
        client.post(
            f"/api/v1/accounts/{a1}/signals/paste",
            headers=headers,
            json={
                "title": f"Plant Intel #{i + 1}",
                "content": f"Operasional 6 pabrik pulp membutuhkan jaringan Private LTE stabil untuk telemetri truk & safety #{i + 1}.",
                "source_type": "field_intel" if i % 2 == 0 else "document",
            },
        )

    # Account B: Banking Sovereign Cloud + SD-WAN + Managed SOC
    a2 = client.post(
        "/api/v1/accounts",
        headers=headers,
        json={
            "company_name": "Bank Mandiri",
            "industry": "Banking & Financial Services",
            "objective": "Modernisasi Sovereign Cloud, SD-WAN Multi-Site & Managed SOC",
            "incumbent_competitor": "Global Hyperscaler & Legacy Telco",
        },
    ).json()["account"]["account_id"]

    client.post(
        f"/api/v1/accounts/{a2}/signals/paste",
        headers=headers,
        json={
            "title": "Banking Modernization Brief",
            "content": "Perlu modernisasi 80 cabang SD-WAN, Sovereign Cloud DRC POJK/UU PDP, dan Managed SOC 24x7.",
            "source_type": "document",
        },
    )

    r1 = client.post(f"/api/v1/accounts/{a1}/agent/run", headers=headers, json={"execution_mode": "free_python"}).json()["run"]
    r2 = client.post(f"/api/v1/accounts/{a2}/agent/run", headers=headers, json={"execution_mode": "free_python"}).json()["run"]

    # Sizing MUST be distinct and tailored to each account!
    assert r1["total_opportunity_idr"] != r2["total_opportunity_idr"]
    assert r1["readiness_score"] != r2["readiness_score"]

    # Solution treatments MUST match domain objective!
    t1 = {o["treatment"] for o in r1["whitespace_opportunities"]}
    t2 = {o["treatment"] for o in r2["whitespace_opportunities"]}
    assert "Hardware / CPE" in t1
    assert any("Private LTE" in o["solution_name"] for o in r1["whitespace_opportunities"])
    assert "Cloud & DC" in t2
    assert any("Sovereign Hybrid Cloud" in o["solution_name"] for o in r2["whitespace_opportunities"])


def test_v2_one_box_autopilot_account_plan_pdf_calendar_ics_and_scheduler(client: TestClient, tmp_path: Path):
    from app.main import get_scheduler
    from app.services.automation_engine import WatchlistAutomationEngine

    test_engine = WatchlistAutomationEngine(db_path=tmp_path / "test_sched.db")
    app.dependency_overrides[get_scheduler] = lambda: test_engine
    headers = {"X-Workspace-User": "architect-v2-autopilot"}

    # 1. Single-box launch: user ONLY enters "RS Siloam" — AI thinks first!
    resp = client.post(
        "/api/v1/autopilot/launch",
        headers=headers,
        json={"target_prompt": "RS Siloam", "execution_mode": "free_python", "watch_interval_hours": 24},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["profile"]["inferred_industry"] == "Healthcare & Hospitals"
    assert data["account"]["company_name"] == "RS Siloam"
    assert data["run"]["swot"] is not None
    assert data["run"]["kyc_profile"] is not None
    assert "Siloam" in data["run"]["kyc_profile"]["legal_entity"]
    assert len(data["run"]["mutual_action_plan"]) == 3
    assert len(data["run"]["pitch_slides"]) == 8

    aid = data["account"]["account_id"]
    rid = data["run"]["run_id"]

    # 1b. Interactive Commercial Deal Sizer live recalculation & persistence
    orig_total = data["run"]["total_opportunity_idr"]
    orig_units = data["run"]["whitespace_opportunities"][0]["unit_count"]
    sized = client.patch(
        f"/api/v1/accounts/{aid}/runs/{rid}/sizing",
        headers=headers,
        json={"items": [{"index": 0, "unit_count": orig_units * 2}]},
    )
    assert sized.status_code == 200
    assert sized.json()["run"]["total_opportunity_idr"] > orig_total
    assert sized.json()["account"]["latest_opportunity_idr"] == sized.json()["run"]["total_opportunity_idr"]

    # 2. Multi-page Account Plan PDF + Consulting PPTX (both Client & Internal audience modes) + Calendar .ics Invite
    pdf = client.get(f"/api/v1/accounts/{aid}/runs/{rid}/export/pdf?audience=internal", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"
    assert len(pdf.content) > 6500  # Multi-page consulting Account Plan PDF with KYC section

    pdf_client = client.get(f"/api/v1/accounts/{aid}/runs/{rid}/export/pdf?audience=client", headers=headers)
    assert pdf_client.status_code == 200
    assert pdf_client.content[:4] == b"%PDF"

    pptx = client.get(f"/api/v1/accounts/{aid}/runs/{rid}/export/pptx?audience=client", headers=headers)
    assert pptx.status_code == 200
    assert pptx.content[:2] == b"PK"

    pptx_internal = client.get(f"/api/v1/accounts/{aid}/runs/{rid}/export/pptx?audience=internal", headers=headers)
    assert pptx_internal.status_code == 200
    assert pptx_internal.content[:2] == b"PK"

    ics = client.get(f"/api/v1/accounts/{aid}/runs/{rid}/export/calendar-ics", headers=headers)
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text
    assert "RS Siloam" in ics.text

    # 3. Automation Status & Trigger-Now pipeline
    sched_status = client.get("/api/v1/automation/status", headers=headers)
    assert sched_status.status_code == 200
    assert sched_status.json()["active_schedules"] == 1

    trig = client.post(f"/api/v1/accounts/{aid}/automation/trigger-now", headers=headers)
    assert trig.status_code == 200
    assert trig.json()["ok"] is True


def test_v32_gemini_thinking_parser_boilerplate_filter_and_my_company_context(client: TestClient):
    # 1. Gemini 4 / 2.5 Thinking model response: parts[0] is thought, parts[1] is real JSON answer!
    sample_gemini_payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"thought": True, "text": "Let me think step by step about the company profile..."},
                        {"text": '{"executive_summary": "Ringkasan bersih tanpa jargon.", "solutions": []}'},
                    ]
                }
            }
        ]
    }
    extracted = _extract_gemini_text(sample_gemini_payload)
    assert "Ringkasan bersih tanpa jargon" in extracted
    assert "step by step" not in extracted

    # 2. Boilerplate website menu/footer snippet filter
    assert _is_low_signal_boilerplate("Pusat Berita", "Pelajari lebih lanjut hubungi kami beranda tentang kami") is True
    assert _is_low_signal_boilerplate(
        "APRIL Group Ekspansi Pabrik Pulp Kerinci",
        "APRIL menginvestasikan USD 500 juta untuk modernisasi jaringan otomasi pabrik di Riau tahun 2026.",
    ) is False

    # 3. My Company Profile + Brochure Upload + Custom Product Catalog isolated per user
    headers_u1 = {"X-Workspace-User": "seller-alpha"}
    headers_u2 = {"X-Workspace-User": "seller-beta"}

    prof_res = client.put(
        "/api/v1/company/profile",
        headers=headers_u1,
        json={
            "company_name": "PT Nusantara Digital Telco",
            "business_unit": "Enterprise Business & Cloud Solutions",
            "tagline": "Enterprise Connectivity, Sovereign Cloud & Industrial Private 5G",
            "core_offerings": [
                "Private LTE/5G Standalone",
                "Managed SD-WAN Multi-Site",
                "Sovereign GPU Cloud",
                "Managed SOC 24x7",
            ],
            "key_differentiators": [
                "Backbone fiber nasional",
                "Data Center Tier-III lokal",
                "SLA 99.95% dalam IDR",
            ],
            "certifications_sla": "ISO 27001, Tier-III DC, SLA 99.95%",
            "presenter_team": "Tim Enterprise Solution",
        },
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["seller_profile"]["company_name"] == "PT Nusantara Digital Telco"

    doc_res = client.post(
        "/api/v1/company/documents",
        headers=headers_u1,
        files=[
            (
                "files",
                (
                    "company_capability_2026.txt",
                    io.BytesIO(
                        b"PT Nusantara Digital Telco menyediakan Private 5G untuk kawasan industri, Managed SD-WAN 1000 cabang, dan Sovereign Cloud Tier-III lokal."
                    ),
                    "text/plain",
                ),
            )
        ],
    )
    assert doc_res.status_code == 200
    assert doc_res.json()["kb_count"] >= 1

    sku_res = client.post(
        "/api/v1/company/catalog",
        headers=headers_u1,
        json={
            "service_id": "NDT-P5G-01",
            "name": "Industrial Private 5G Standalone Core",
            "treatment": "Connectivity",
            "billing_model": "OTC+MRC",
            "uom": "Zone Core / Bulan",
            "otc_idr": 650000000,
            "mrc_idr": 165000000,
            "margin_pct": 42.0,
            "notes": "Industrial multi-cell Private 5G core with SLA 99.95%",
        },
    )
    assert sku_res.status_code == 200
    assert any(item["service_id"] == "NDT-P5G-01" for item in sku_res.json()["rate_card"])

    # Verify isolation: user 2 does NOT see user 1's company profile or SKU
    sync_u1 = client.get("/api/v1/suite/sync", headers=headers_u1).json()
    sync_u2 = client.get("/api/v1/suite/sync", headers=headers_u2).json()
    assert sync_u1["seller_profile"]["company_name"] == "PT Nusantara Digital Telco"
    assert sync_u2["seller_profile"]["company_name"] == ""
    assert not any(item["service_id"] == "NDT-P5G-01" for item in sync_u2["rate_card"])

    # Verify agent run embeds seller_company_name into run state & exports cleanly
    acc = client.post(
        "/api/v1/accounts",
        headers=headers_u1,
        json={
            "company_name": "PT Industri Pulp Sumatera",
            "industry": "Manufacturing & Automotive",
            "objective": "Private LTE & IoT Pabrik",
            "incumbent_competitor": "Legacy Radio Vendor",
        },
    ).json()["account"]
    run = client.post(
        f"/api/v1/accounts/{acc['account_id']}/agent/run",
        headers=headers_u1,
        json={"execution_mode": "free_python", "auto_osint": False},
    ).json()["run"]
    assert run["seller_company_name"] == "PT Nusantara Digital Telco"

    pptx_res = client.get(
        f"/api/v1/accounts/{acc['account_id']}/runs/{run['run_id']}/export/pptx?audience=client",
        headers=headers_u1,
    )
    assert pptx_res.status_code == 200
    assert pptx_res.content[:2] == b"PK"

    pdf_res = client.get(
        f"/api/v1/accounts/{acc['account_id']}/runs/{run['run_id']}/export/pdf?audience=internal",
        headers=headers_u1,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"
    assert len(pdf_res.content) > 6500


def test_v40_cumulative_memory_sizing_learning_and_strict_live_policy(client: TestClient):
    headers = {"X-Workspace-User": "architect-v4-memory"}

    # 1. Strict Live AI policy: requesting live_byok or company auto-research without API key returns 400 (NO silent fallback!)
    auto_res = client.post(
        "/api/v1/company/auto-research",
        headers=headers,
        json={"company_name": "PT Nusantara Digital Telco"},
    )
    assert auto_res.status_code == 400

    acc = client.post(
        "/api/v1/accounts",
        headers=headers,
        json={
            "company_name": "PT Logistik Nusantara",
            "industry": "Logistics, Port & Supply Chain",
            "objective": "SD-WAN 20 Gudang",
            "incumbent_competitor": "Legacy ISP",
        },
    ).json()["account"]

    live_no_key = client.post(
        f"/api/v1/accounts/{acc['account_id']}/agent/run",
        headers=headers,
        json={"execution_mode": "live_byok", "auto_osint": False},
    )
    assert live_no_key.status_code == 400

    # 2. Every user input (Field Intel + Deal Sizer unit/price edit) compounds into AI Learning Memory!
    client.post(
        f"/api/v1/accounts/{acc['account_id']}/signals/paste",
        headers=headers,
        json={"title": "Meeting CFO", "content": "CFO meminta 100% OpEx tanpa CapEx untuk 20 gudang.", "source_type": "field_intel"},
    )
    run = client.post(
        f"/api/v1/accounts/{acc['account_id']}/agent/run",
        headers=headers,
        json={"execution_mode": "free_python", "auto_osint": False},
    ).json()["run"]

    sized = client.patch(
        f"/api/v1/accounts/{acc['account_id']}/runs/{run['run_id']}/sizing",
        headers=headers,
        json={"items": [{"index": 0, "unit_count": 20, "unit_otc_idr": 15000000, "unit_monthly_idr": 8500000}]},
    )
    assert sized.status_code == 200
    assert sized.json()["run"]["whitespace_opportunities"][0]["unit_count"] == 20

    mem_res = client.get("/api/v1/memory", headers=headers)
    assert mem_res.status_code == 200
    mem_types = {m["memory_type"] for m in mem_res.json()["memories"]}
    assert "field_intel" in mem_types
    assert "sizing_correction" in mem_types

    sync_res = client.get("/api/v1/suite/sync", headers=headers).json()
    assert sync_res["memories_count"] >= 2
    assert "profile_sync_status" in sync_res


def test_v45_chunked_rag_kb_search_catalog_bulk_deal_builder_and_sse_stream(client: TestClient):
    headers = {"X-Workspace-User": "architect-v45-suite"}

    # 1. Chunked RAG Knowledge Base upload + BM25 search
    brochure_text = (
        "Profil Kapabilitas Layanan Sovereign GPU Cloud & Data Center Tier-III.\n"
        "Kami menyediakan Private 5G Standalone untuk kawasan pabrik pulp dan pertambangan dengan SLA 99.95%.\n"
        "Managed SD-WAN mendukung konektivitas multi-cabang hingga 1.000 lokasi dengan enkripsi end-to-end.\n"
        "Managed SOC 24x7 membantu kepatuhan regulasi POJK dan UU PDP dengan tim incident response lokal."
    ).encode("utf-8")
    up_doc = client.post(
        "/api/v1/company/documents",
        headers=headers,
        files=[("files", ("company_solutions_2026.txt", io.BytesIO(brochure_text), "text/plain"))],
    )
    assert up_doc.status_code == 200
    assert up_doc.json()["kb_count"] >= 1

    rag_res = client.post(
        "/api/v1/company/kb/search",
        headers=headers,
        json={"query": "Private 5G Standalone pabrik SLA", "top_k": 5},
    )
    assert rag_res.status_code == 200
    rag_body = rag_res.json()
    assert rag_body["count"] >= 1
    assert rag_body["hits"][0]["page_number"] >= 1
    assert rag_body["hits"][0]["score"] > 0
    assert "Private 5G" in rag_body["hits"][0]["content"]

    # 2. Universal AI Catalog Importer (bulk save + strict live key check on extract-text)
    no_key_ext = client.post(
        "/api/v1/company/catalog/extract-text",
        headers=headers,
        json={"text": "Penawaran SD-WAN Managed: OTC Rp 15 Juta, MRC Rp 6.5 Juta per cabang", "source_name": "wa_quote.txt"},
    )
    assert no_key_ext.status_code == 400

    bulk_res = client.post(
        "/api/v1/company/catalog/bulk",
        headers=headers,
        json={
            "items": [
                {
                    "service_id": "CAT-SDW-01",
                    "name": "Managed SD-WAN Enterprise",
                    "treatment": "Connectivity",
                    "billing_model": "OTC+MRC",
                    "uom": "Site / Bulan",
                    "otc_idr": 15000000,
                    "mrc_idr": 6500000,
                    "margin_pct": 38.0,
                    "notes": "Termasuk CPE & monitoring 24x7",
                },
                {
                    "service_id": "CAT-SOC-01",
                    "name": "Managed SOC 24x7 Essentials",
                    "treatment": "ICT Service",
                    "billing_model": "MRC (OpEx)",
                    "uom": "Paket / Bulan",
                    "otc_idr": 50000000,
                    "mrc_idr": 45000000,
                    "margin_pct": 42.0,
                    "notes": "SIEM + Incident Response lokal",
                },
            ]
        },
    )
    assert bulk_res.status_code == 200
    assert bulk_res.json()["saved_count"] == 2

    sync_data = client.get("/api/v1/suite/sync", headers=headers).json()
    sku_ids = {item["service_id"] for item in sync_data["rate_card"]}
    assert "CAT-SDW-01" in sku_ids
    assert "CAT-SOC-01" in sku_ids

    # 3. Create account + Real-Time SSE Streaming run endpoint (`run-stream`)
    acc = client.post(
        "/api/v1/accounts",
        headers=headers,
        json={
            "company_name": "PT Energi Tambang Nusantara",
            "industry": "Mining, Oil & Gas / Energy",
            "objective": "Konektivitas SD-WAN 10 Site Tambang & Managed SOC 24x7",
            "incumbent_competitor": "Legacy VSAT Vendor",
        },
    ).json()["account"]
    aid = acc["account_id"]

    stream_res = client.post(
        f"/api/v1/accounts/{aid}/agent/run-stream",
        headers=headers,
        json={"execution_mode": "free_python", "output_language": "id", "currency": "IDR", "auto_osint": False},
    )
    assert stream_res.status_code == 200
    assert "text/event-stream" in stream_res.headers.get("content-type", "")
    assert '"type": "progress"' in stream_res.text
    assert '"type": "complete"' in stream_res.text

    # Fetch saved run_id from account detail
    detail = client.get(f"/api/v1/accounts/{aid}", headers=headers).json()
    assert len(detail["runs"]) >= 1
    rid = detail["runs"][0]["run_id"]

    # 4. Flexible Commercial Deal Builder (5 years / 60 months, 2 custom/catalog items)
    builder_res = client.put(
        f"/api/v1/accounts/{aid}/runs/{rid}/deal-builder",
        headers=headers,
        json={
            "contract_months": 60,
            "items": [
                {
                    "treatment": "Connectivity",
                    "solution_name": "Managed SD-WAN Enterprise",
                    "matched_sku": "CAT-SDW-01",
                    "pricing_source": "catalog",
                    "billing_model": "OTC+MRC",
                    "unit_count": 10,
                    "unit_label": "Site",
                    "unit_otc_idr": 15000000,
                    "unit_monthly_idr": 6500000,
                    "phase": "Phase 1 (Q1-Q2)",
                    "rationale": "Konektivitas 10 site tambang aktif",
                    "sizing_assumption": "10 site x (OTC 15Jt + MRC 6.5Jt x 60 bln)",
                },
                {
                    "treatment": "ICT Service",
                    "solution_name": "Managed SOC 24x7 Essentials",
                    "matched_sku": "CAT-SOC-01",
                    "pricing_source": "catalog",
                    "billing_model": "MRC (OpEx)",
                    "unit_count": 1,
                    "unit_label": "Paket",
                    "unit_otc_idr": 50000000,
                    "unit_monthly_idr": 45000000,
                    "phase": "Phase 1 (Q1-Q2)",
                    "rationale": "Proteksi operasional tambang 24x7",
                    "sizing_assumption": "1 paket SOC x (OTC 50Jt + MRC 45Jt x 60 bln)",
                },
            ],
        },
    )
    assert builder_res.status_code == 200
    updated_run = builder_res.json()["run"]
    expected_total = (15_000_000 + 6_500_000 * 60) * 10 + (50_000_000 + 45_000_000 * 60) * 1
    assert len(updated_run["whitespace_opportunities"]) == 2
    assert updated_run["whitespace_opportunities"][0]["contract_months"] == 60
    assert updated_run["total_opportunity_idr"] == expected_total
    slide6 = next(s for s in updated_run["pitch_slides"] if s["slide_number"] == 6)
    assert "5 Tahun" in slide6["title"] or "5 Tahun" in slide6["subtitle"] or "5-Year" in slide6["title"]

    mem_res = client.get("/api/v1/memory", headers=headers).json()
    assert any(m["memory_type"] == "sizing_correction" and "5 thn" in m["summary"] for m in mem_res["memories"])





