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

## Key Features Implemented (`v2.0 Enterprise Auto-Pilot`)

- **Zero-Friction 1-Box Auto-Pilot Launchpad (AI Thinks First):**
  - Enter just a target company name (e.g., `"PT Bank Mandiri"` or `"April Asia — Private LTE"`, plus optional Annual Report PDF) → **Agent 0 (AI Auto-Profiler)** automatically detects industry vertical, business model, regulatory pressures, likely incumbents, entry wedge, harvests multi-angle Web/News OSINT, runs the full LangGraph multi-agent pipeline, and activates background monitoring in **1 click**.
- **Dual Execution Modes (Zero Friction + Full-Pipeline Live BYOK AI):**
  - **Public Demo Sandbox (`Rp 0`, No Login):** Pre-loaded with 2 synthetic Indonesian enterprise accounts + sandbox webhooks to test the full end-to-end flow immediately.
  - **Authenticated Live RLS + Full-Pipeline BYOK AI Mode:** Supabase Auth login starting cleanly at `0` accounts, synced with App #1's shared `product_catalog` (Rate Card), `kb_documents` (RAG KB), and AES-256 encrypted `user_credentials` BYOK Vault. In `live_byok` mode, the LLM synthesizes the entire Account Thesis, SWOT, Buying Committee hooks/questions, Solution Rationales, and Incumbent Battlecard (all protected by pre-LLM PII redaction).
- **Consulting-Grade Executive Deliverables (Default Bahasa Indonesia + IDR, EN/USD Toggle):**
  - **Multi-Page Strategic Account Plan PDF (4–5 Pages):** Dark navy/emerald executive cover, 4 KPI metric cards, Company Business & Regulatory Profile, 2×2 colored SWOT matrix, vector horizontal **MEDDPICC** scorecard bars, Multi-Treatment Commercial Sizing table, Buying Committee matrix, Two-Column Competitor Battlecard, **30-60-90 Day Mutual Action Plan**, HITL Governance Sign-Off, and Evidence Appendix.
  - **7-Slide Consulting Executive POV Pitching Deck (`.pptx` 16:9 + Live 1:1 Browser Preview):** 7 distinct consulting slide layouts — Dark Cover with 3 KPI Tiles, 2×2 Signal Intelligence Grid, Split Before vs. After Cost of Inaction Comparison, Multi-Column Phased Architecture, KPI Strip + Native Financial Chart, Two-Column Battlecard + Red-Team Defense, and 3-Phase Horizontal 30-60-90 Timeline.
- **Real Working Automation Engine:**
  - **Background Watchlist Scheduler (`asyncio`):** Per-account auto-monitoring (`Every 6h / Daily / Weekly` + `Trigger Now`) detecting breaking delta signals and auto-firing webhook alerts.
  - **Instant Actionable Automations:** **Calendar Discovery Invite (`.ics`)** opening directly in Outlook/Google Calendar, **1-Click Open Email (`mailto:`)**, **1-Click WhatsApp Brief (`wa.me`)**, SSRF-guarded **Webhooks** (Slack, Teams, Discord, **n8n/Make/Zapier**, CRM), and **1-Click Cross-App Handoff → App #1 (`public.rfp_projects`)**.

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
