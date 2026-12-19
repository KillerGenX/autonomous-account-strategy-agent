# AccountPilot — Autonomous Enterprise Account Strategy Agent

> **Enterprise AI Solutions Portfolio Suite · App #2 (Autonomous AI, Multi-Agent Systems & Automation)**
> Stateful **LangGraph** multi-agent pre-sales strategist with **Real-Time SSE Streaming**, **Google Cloud Vertex AI + Gemini + OpenAI BYOK**, **Chunked RAG Knowledge Base**, **Universal AI Product Catalog Importer**, **Cumulative Supabase Memory**, and a **Flexible Commercial Deal Builder** — synced 2-way with App #1 ([`enterprise-rfp-architect`](https://github.com/KillerGenX/enterprise-rfp-architect)) via a shared Supabase RLS suite.

[![CI](https://github.com/KillerGenX/autonomous-account-strategy-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/KillerGenX/autonomous-account-strategy-agent/actions/workflows/ci.yml)

---

## Why AccountPilot? (Proactive Hunting vs. Reactive RFP Response)

| Portfolio Pillar | Application | Enterprise Pre-Sales Stage | Core AI & Engineering Pattern |
|---|---|---|---|
| **App #1 — Applied AI** | [`enterprise-rfp-architect`](https://github.com/KillerGenX/enterprise-rfp-architect) | **Reactive / Inbound** (Client sends KAK / TOR / RFP) | Multi-User Chunked RAG + Universal Pricing Importer + Commercial BoQ/TCO Architect |
| **App #2 — Autonomous AI (This Repo)** | **`autonomous-account-strategy-agent`** | **Proactive / Outbound** (Account hunting & C-level pitching *before* RFP) | **LangGraph Multi-Agent + Real-Time SSE Streaming + Self-Critique Loop + Cumulative Memory + HITL Approval Gate + Webhook Automation** |

---

## Stateful LangGraph Architecture (`v4.5`)

```mermaid
flowchart LR
    Intake["1-Box Auto-Pilot Intake<br/>Web OSINT · News RSS · URL<br/>PDF/DOCX/XLSX · Field Intel"] --> A1["Agent 1<br/>Deep Company KYC &<br/>Evidence Map [E1..En]"]
    A1 --> A2["Agent 2<br/>Pure Live AI Strategist &<br/>Deal Builder (1–4 Pillars)<br/>RAG KB + Product Catalog + DB Memory"]
    A2 --> A3["Agent 3<br/>Red-Team CIO/CFO Critic,<br/>Battlecard & Slide Copy"]
    A3 -->|"Readiness < 78<br/>(Surgical Fast Revision)"| A2
    A3 -->|"Readiness >= 78"| A4["Agent 4<br/>8-Slide Consulting Deck (.pptx)<br/>+ Multi-Page Account Plan (.pdf)"]
    A4 --> HITL{"HITL Approval Gate<br/>WAITING_APPROVAL"}
    HITL -->|"Inject Field Intel / Edit Deal Builder"| A1
    HITL -->|"Approve & Dispatch"| A5["Automation & Handoff<br/>Email · WhatsApp · .ics Invite<br/>Slack/Teams/n8n/CRM Webhooks<br/>1-Click Handoff -> App #1"]
```

---

## Key Capabilities Implemented (`v4.5` — ~50% Enterprise Vision Verified Live)

- **100% Pure Live AI for Authenticated Users + Public Demo Sandbox:**
  - **Public Demo Sandbox (`Rp 0`, No Login):** Isolated synthetic Indonesian enterprise accounts to preview the full workflow safely.
  - **Live Supabase Auth + RLS Workspace:** Starts cleanly at `0` accounts and runs **100% Pure Live AI** (strict enforcement — zero silent template fallbacks) powered by user-owned credentials.
- **Multi-Provider Encrypted BYOK Vault (`AES-256`) + Live Model Discovery:**
  - Native support for **Google Cloud Vertex AI (Service Account JSON with native RS256 OAuth2 JWT minting)**, **Google Gemini AI Studio**, and **OpenAI-Compatible endpoints** (OpenRouter, Groq, DeepSeek, etc.).
  - Dynamic live model scanning (no hardcoded model lists), thinking-model `thought: true` response filtering (`gemini-4-hydrogen`, `gemini-4-neon`, `gemini-2.5-pro`), smart timeouts (`55s` search / `150s` reasoning), and pre-LLM **PII Redaction Guardrail** (email, phone, NPWP/NIK, IPv4).
- **Real-Time SSE Streaming + Resilient Surgical Self-Critique:**
  - Live per-agent progress streaming (`POST /api/v1/autopilot/launch-stream` & `/agent/run-stream`) showing exact elapsed seconds, agent status, and Red-Team Self-Critique loop triggers (`< 78`).
  - Fast surgical revision pass (~18s on Vertex Hydrogen) with **Pass #1 preservation resilience** so completed analysis is never lost on transient model timeouts.
- **Unified `My Company` Hub (Synced 2-Way with App #1 via Supabase):**
  - **Seller Profile + 1-Box AI Auto-Research:** Type your own company name → AI researches offerings, differentiators, and SLA certifications into `public.seller_profiles`.
  - **Chunked RAG Knowledge Base (`public.kb_documents` + `public.kb_chunks`):** Page/slide-aware chunking for PDF, DOCX, PPTX, XLSX, CSV, and TXT + BM25-weighted Top-8 retrieval injected into Agent 2 & Agent 3 + interactive **`Test RAG search`** bar.
  - **Universal AI Product Catalog & Pricing Importer (`public.product_catalog`):** Upload any quotation PDF, Word proposal, Excel BoQ, PPTX deck, CSV, or paste raw email/WhatsApp quotes → Live AI extracts structured SKUs into an editable review table → 1-click bulk save to Supabase.
  - **Cumulative AI Learning Memory (`public.agent_memory`):** Every field note, client upload, and Commercial Deal Builder adjustment is saved to Supabase so future runs become progressively smarter.
- **Flexible Commercial Deal Builder:**
  - Adjustable contract duration (**`1 Yr / 2 Yr / 3 Yr / 4 Yr / 5 Yr`** or custom `1–120 months`), `+ From Catalog` SKU picker, `+ Custom Item`, line deletion, inline editing of Treatment (`Connectivity`, `Cloud & DC`, `ICT Service`, `License Software`, `Hardware / CPE`), Qty, UOM, OTC, MRC/bln, and Billing Model (`OTC+MRC`, `MRC (OpEx)`, `ARC`, `One-Time`).
  - Live Total OTC · Total MRC/bln · Total Contract KPIs + Recharts mix chart synced directly to Slide 1/4/5/6, PPTX, PDF, and AI Learning Memory.
- **Executive Deliverables & Automations (Anti-Slop UI, Light & Dark Mode):**
  - **8-Slide Consulting Pitch Deck (`.pptx` 16:9 + 1:1 Browser Studio Preview)** including dedicated **Company KYC** slide + Client/Internal audience toggle.
  - **Multi-Page Strategic Account Plan (`.pdf`)**, Calendar Invite (`.ics`), Background Watchlist Scheduler (`asyncio`), SSRF-guarded Webhooks (Slack, Teams, Discord, n8n, CRM), and **1-Click Handoff → App #1 (`public.rfp_projects`)**.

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
Open **`http://localhost:3000`** — Public Demo Sandbox works instantly; click **Sign In** to connect your shared Supabase account (`docs/supabase_schema_agent.sql` + App #1's `docs/supabase_schema.sql`).

---

## Honest Current Status (`v4.5` ≈ 50%) & Roadmap to Production (`v5.0+`)

**What Works Solidly Today (`v4.5`):**
- End-to-end Pure Live AI multi-agent research & strategy verified live on **Google Cloud Vertex AI (`gemini-4-hydrogen` / `gemini-4-neon`)**, **Supabase Auth + RLS**, shared `product_catalog`, chunked `kb_chunks` RAG, cumulative `agent_memory`, Flexible Commercial Deal Builder, Real-Time SSE streaming, and 8-slide PPTX + multi-page PDF exports (`11/11 pytest` + clean `next build`).

**Remaining 50% — Planned Production Enterprise Roadmap (`v5.0+`):**
1. **Dense Vector + Hybrid Reranker (`pgvector`):** Upgrade BM25 chunk retrieval on `public.kb_chunks` to true hybrid Dense Vector + BM25 + Cross-Encoder reranking with clickable inline citation previews.
2. **True Multi-Hop Autonomous Web/Filing Research Agent:** Equip Agent 1 with verified IDX/OJK/annual-report PDF crawling, financial ratio extraction, and executive org-chart discovery.
3. **Branded Corporate PPTX Master Templates & Visual Diagrams:** Allow uploading company `.pptx` master templates and rendering crisp editable native charts/architecture diagrams inside Slide 4 & Slide 6.
4. **Live Two-Way CRM & Calendar OAuth Sync:** Real HubSpot / Salesforce opportunity sync and direct Google Workspace / Microsoft 365 email & calendar integration.
5. **Production Multi-Worker Deployment:** Persistent background worker queue (Celery/Temporal/Supabase Edge Cron) + distributed Redis SSE pub/sub for multi-user cloud deployments.

---

## Confidentiality & License
All demo scenarios, pricing figures, and account triggers are **100% synthetic** and contain zero proprietary employer, client, or GCP credential data. Licensed under MIT.
