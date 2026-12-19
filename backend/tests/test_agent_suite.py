"""Comprehensive Pytest Suite for AccountPilot Autonomous Account Strategy Agent."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.pii_guardrail import sanitize_pii
from app.main import app, get_store, get_vault
from app.core.security import CredentialVault
from app.services.account_store import AccountStore
from app.services.intelligence_harvester import _is_safe_public_url


@pytest.fixture()
def client(tmp_path: Path):
    test_db = tmp_path / "test_agent.db"
    store = AccountStore(db_path=test_db)
    vault = CredentialVault(db_path=test_db)
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_vault] = lambda: vault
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
    assert len(run_v1["pitch_slides"]) == 7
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
    assert len(data["run"]["mutual_action_plan"]) == 3
    assert len(data["run"]["pitch_slides"]) == 7

    aid = data["account"]["account_id"]
    rid = data["run"]["run_id"]

    # 2. Multi-page Account Plan PDF + Consulting PPTX + Calendar .ics Invite
    pdf = client.get(f"/api/v1/accounts/{aid}/runs/{rid}/export/pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"
    assert len(pdf.content) > 6000  # Multi-page consulting Account Plan PDF

    pptx = client.get(f"/api/v1/accounts/{aid}/runs/{rid}/export/pptx", headers=headers)
    assert pptx.status_code == 200
    assert pptx.content[:2] == b"PK"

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


