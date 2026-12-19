# AccountPilot — Autonomous Enterprise Account Strategy Agent

> **Enterprise AI Solutions Portfolio Suite · App #2 (Autonomous AI, Multi-Agent Systems & Automation)**
> Stateful **LangGraph** multi-agent pre-sales strategist that transforms multi-source OSINT, Annual Reports, URLs, and insider Field Intel into **MEDDPICC qualification**, **Red-Team Incumbent Battlecards**, **7-Slide Executive POV Pitching Decks (`.pptx`)**, and **Human-in-the-Loop (HITL) Webhook Automation** — seamlessly synced with App #1 ([`enterprise-rfp-architect`](https://github.com/KillerGenX/enterprise-rfp-architect)) via a shared Supabase RLS suite.

[![CI](https://github.com/KillerGenX/autonomous-account-strategy-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/KillerGenX/autonomous-account-strategy-agent/actions/workflows/ci.yml)

---

## Why AccountPilot? (Proactive Hunting vs. Reactive RFP Response)

| Portfolio Pillar | Application | Enterprise Pre-Sales Stage | Core AI & Engineering Pattern |
|---|---|---|---|
| **App #1 — Applied AI** | [`enterprise-rfp-architect`](https://github.com/KillerGenX/enterprise-rfp-architect) | **Reactive / Inbound** (Client sends KAK / TOR / RFP) | Multi-User Hybrid RAG + Rate Card TCO Engine |
| **App #2 — Autonomous AI (This Repo)** | **`autonomous-account-strategy-agent`** | **Proactive / Outbound** (Account hunting & C-level pitching *before* RFP) | **LangGraph Stateful Multi-Agent + Self-Critique Loop + HITL Approval Gate + Webhook Automation** |

---

## Stateful LangGraph Architecture

```mermaid
flowchart LR
    Intake["Multi-Source Intake<br/>DuckDuckGo · News RSS<br/>URL Scraper · PDF/DOCX/XLSX<br/>Field Intel"] --> A1["Agent 1<br/>Intelligence Harvester<br/>Evidence Map [E1..En]"]
    A1 --> A2["Agent 2<br/>Solution Strategist<br/>MEDDPICC · Buying Committee<br/>Rate Card Sizing (IDR/USD)"]
    A2 --> A3["Agent 3<br/>Red-Team & Battlecard<br/>Skeptical CIO/CFO/CISO"]
    A3 -->|"Readiness < 78<br/>(Autonomous Revision)"| A2
    A3 -->|"Readiness >= 78"| A4["Agent 4a<br/>7-Slide Executive POV<br/>Pitching Deck (.pptx)"]
    A4 --> HITL{"HITL Approval Gate<br/>WAITING_APPROVAL"}
    HITL -->|"Inject Field Intel (v+1)"| A1
    HITL -->|"Approve & Dispatch"| A5["Agent 4b · Automation<br/>Playbook · Outbound Sequence<br/>Slack/Teams/CRM Webhooks<br/>1-Click Handoff to App #1"]
```

---

## Key Features Implemented (`v1.0 Functional MVP`)

- **Dual Execution Modes (Zero Friction + Enterprise Security):**
  - **Public Demo Sandbox (`Rp 0`, No Login):** Pre-loaded with 2 synthetic Indonesian enterprise accounts (*PT Bank Nusantara Digital Tbk* & *PT Borneo Energi Mineral Tbk*) so anyone can test the full LangGraph workflow, self-critique loop, HITL Field Intel steering, interactive 7-slide Pitching Deck preview, and sandbox Slack/CRM webhooks immediately.
  - **Authenticated Live RLS + BYOK Mode:** Supabase Auth login with strict per-user PostgreSQL RLS (`auth.uid() = user_id`), starting cleanly at `0` accounts, synced with your shared AES-256 encrypted Gemini / OpenAI / OpenRouter BYOK Vault.
- **Multi-Source OSINT & Document Harvester:**
  - Free live **DuckDuckGo Web Search** + **Google News RSS** trigger harvesting.
  - SSRF-guarded **Multi-URL Live Scraper** (`httpx` + `BeautifulSoup4`).
  - Multi-format file upload parser (**PDF** with `[Hal. X]` page citations, **DOCX**, **XLSX**, **CSV**, **TXT/MD**) + **Field Intel** ingestion.
  - **Autonomous Signal Watchlist** with Delta Re-Scan detection (`+N new` trigger badges).
- **Evidence-Linked Zero-Hallucination Traceability:** Every MEDDPICC finding, white-space opportunity, and Pitching Deck slide carries clickable `[E1]` citation badges showing the exact verified source snippet.
- **Incumbent Competitor Battlecard & Red-Team Self-Critique:** Attacks the strategy as a skeptical CIO, CFO, and CISO; generates displacement plays & landmine discovery questions; automatically loops back to revise strategy if readiness < 78.
- **Human-in-the-Loop (HITL) Steering & Versioned Runs:** Pause cleanly at `WAITING_APPROVAL`, inject insider Field Intel (*"CFO anti-CapEx, kontrak incumbent habis Q3"*), and regenerate versioned strategies (`v1 → v2`) before approving outbound actions.
- **Executive Deliverables (Default Bahasa Indonesia + IDR, EN/USD Toggle):**
  - **Interactive 7-Slide 16:9 Proactive Executive POV Pitching Deck** (live browser carousel + `.pptx` export with native commercial chart & speaker notes).
  - **A4 Executive Account Plan (`.pdf` & `.md`)**, **C-Level Discovery Call Playbook**, and **Multi-Channel Outbound Sequence** (Email, LinkedIn DM, WhatsApp Brief).
  - **1-Click Cross-App Handoff → App #1 (`enterprise-rfp-architect`)** via shared Supabase `public.rfp_projects`.

---

## Quick Start (Local Development)

### 1. Backend (Python 3.12 + FastAPI + LangGraph)
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend (Next.js 15 + Tailwind v4 + Framer Motion + Recharts)
```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```
Open **`http://localhost:3000`** — Public Demo Sandbox works instantly; click **Sign In (Live RLS)** to connect your shared Supabase account (`docs/supabase_schema_agent.sql`).

---

## Honest Current Status & Enterprise 2.0 Roadmap

**Current State (`v1.0 Functional MVP`):** Complete end-to-end LangGraph multi-agent orchestration, multi-source OSINT/document intake, interactive HITL steering, 7-slide PPTX/PDF/MD exporters, webhook automation, shared Supabase RLS sync, and 1-click App #1 handoff — verified via `pytest` and Next.js static export (`npm run build`).

**Planned Next-Phase Enhancements (`v2.0`):**
1. **Scheduled Cron Watchlist Worker:** Automated daily/weekly background delta scanning with automatic Slack/Teams executive trigger alerts.
2. **Deep LLM Per-Node Structured Tool Calling:** Autonomous multi-hop web research tool loops inside LangGraph for Live BYOK mode (SEC/IDX financial filings & org-chart inference).
3. **Live Two-Way CRM Connectors:** Native HubSpot & Salesforce OAuth sync (reading live deal stages back into MEDDPICC).
4. **Custom Branded PPTX Master Templates:** Uploadable corporate slide masters & dynamic Mermaid architecture diagrams embedded directly into Slide 4.

---

## Confidentiality & License
All demo scenarios, pricing figures, and account triggers are **100% synthetic** and contain zero proprietary employer or client data. Licensed under MIT.
