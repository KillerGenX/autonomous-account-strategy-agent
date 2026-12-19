# Product Requirements Document (PRD) — AccountPilot (v1.0)

## 1. Problem Statement
Enterprise Solution Architects and B2B Account Teams spend days researching target accounts before a formal RFP/KAK/TOR ever exists—scanning Annual Reports, industry news, regulatory mandates (UU PDP, POJK, TKDN), estimating deal sizing, preparing against incumbent competitors, and drafting executive pitching decks.

**AccountPilot** complements **App #1 (`enterprise-rfp-architect`)** by shifting from *reactive tender response* to **proactive autonomous account strategy** powered by a stateful **LangGraph multi-agent workflow** with mandatory **Human-in-the-Loop (HITL)** governance.

## 2. Core User Personas
1. **Enterprise Solution Architect:** Needs evidence-backed architecture white-space mapping, MEDDPICC qualification, incumbent battlecards, and an executive 7-slide POV Pitching Deck.
2. **Enterprise Account Manager / Pre-Sales Lead:** Injects insider Field Intel (renewal windows, CFO OpEx preferences), triggers Watchlist delta scans, and approves automated CRM/Slack dispatch.
3. **Portfolio Reviewer / Technical Evaluator:** Tests the entire multi-agent workflow immediately in **Public Demo Sandbox** (zero login, zero API cost).

## 3. Key Capabilities (v1.0 Implemented)
- **Multi-Source OSINT & Document Intake:** Free DuckDuckGo web search, Google News RSS feed harvesting, SSRF-guarded Multi-URL web scraper, multi-format document parser (PDF with `[Hal. X]` page citations, DOCX, XLSX, CSV, TXT), and Field Intel ingestion.
- **Stateful LangGraph Multi-Agent Orchestrator:**
  - *Agent 1 (Intelligence Harvester):* Normalizes signals & builds clickable Evidence Trace Map (`[E1]..[En]`).
  - *Agent 2 (Solution Strategist):* Synthesizes MEDDPICC 8-dimension score, Buying Committee personas (CIO/CFO/CISO/Procurement), and Multi-Treatment White-Space Opportunities synced with shared Supabase Rate Card SKUs (`IDR`/`USD`).
  - *Agent 3 (Red-Team Challenger):* Attacks strategy from skeptical CIO/CFO/CISO perspectives, generates Incumbent Battlecard & Landmine Questions, and triggers an **autonomous conditional self-critique revision loop** when readiness < 78.
  - *Agent 4a (Pitch Deck Builder):* Synthesizes an interactive 7-slide 16:9 Proactive Executive POV Pitching Deck (`.pptx` with native chart & speaker notes).
  - *HITL Gate (`WAITING_APPROVAL`):* Pauses execution for human review, supports **Inject Field Intel & Versioned Re-run (`v1 → v2`)**, **Approve & Dispatch**, or **Reject**.
  - *Agent 4b (Action Dispatcher):* Post-approval generation of C-Level Discovery Call Playbook, Multi-Channel Outbound Sequence (Email / LinkedIn / WhatsApp), and Slack/Teams/CRM Webhook dispatch.
- **Cross-App Enterprise Suite Integration:** Shares Supabase project (`enterprise-ai-suite`) Auth, AES-256 BYOK Vault (`user_credentials`), Rate Card (`product_catalog`), RAG KB (`kb_documents`), and provides **1-Click Handoff** into App #1 (`rfp_projects`).
- **Dual-Mode Execution:** Zero-cost **Public Demo / Free Python Deterministic Mode** + **Authenticated Live RLS + BYOK LLM Mode** (Gemini / OpenAI / OpenRouter) protected by pre-LLM PII redaction.

## 4. Non-Goals & Confidentiality Guardrails
- No real employer rate cards, proprietary architectures, or confidential customer data are stored in the repository; all demo datasets are 100% synthetic.
- Outbound automation never fires autonomously without explicit human approval at the HITL Gate.
