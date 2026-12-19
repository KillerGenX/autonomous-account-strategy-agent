# System & LangGraph Architecture — AccountPilot

## 1. Stateful LangGraph Multi-Agent Workflow

```mermaid
flowchart TD
    IN["Multi-Source Intake<br/>(Web OSINT · News RSS · URL Scraper · PDF/DOCX/XLSX · Field Intel)"] --> H["Agent 1: Intelligence Harvester<br/>Evidence Map [E1..En] + Shared Suite Sync"]
    H --> S["Agent 2: Enterprise Solution Strategist<br/>MEDDPICC · Buying Committee · Multi-Treatment Sizing (IDR/USD)"]
    S --> R["Agent 3: Red-Team Challenger & Battlecard<br/>Skeptical CIO/CFO/CISO Critique + Readiness Score"]
    R -->|"Readiness < 78 & Revisions < 1<br/>(Autonomous Self-Critique Loop)"| S
    R -->|"Readiness >= 78"| D["Agent 4a: Executive POV Pitch Deck Builder<br/>7-Slide 16:9 PPTX + Native Chart + Citations"]
    D --> G{"HITL Approval Gate<br/>(WAITING_APPROVAL)"}
    G -->|"Inject Field Intel & Re-run (v+1)"| H
    G -->|"Reject"| X["Archived as REJECTED"]
    G -->|"Approve & Dispatch"| A["Agent 4b: Action & Automation Dispatcher<br/>Discovery Playbook · Outbound Sequence · Webhooks · RFP Handoff"]
```

## 2. Shared Multi-App Supabase Architecture (`enterprise-ai-suite`)

```mermaid
flowchart LR
    UI["Next.js 15 Static Frontend<br/>(Cloudflare Pages · Light/Dark Studio)"] -->|Bearer JWT| API["FastAPI + LangGraph Backend<br/>(HF Spaces Docker · UID 1000)"]
    API -->|PII Guardrail| LLM["Dual Engine:<br/>Free Python (Rp 0) OR Live BYOK LLM"]
    API -->|User JWT RLS| SB[("Shared Supabase PostgreSQL<br/>enterprise-ai-suite")]
    SB --> T1["App #2 Owned Tables<br/>agent_accounts · agent_signals · agent_runs<br/>agent_webhooks · agent_audit_logs"]
    SB --> T2["Shared Suite Tables (App #1)<br/>user_credentials · product_catalog<br/>kb_documents · rfp_projects (Handoff)"]
    API -->|SSRF Guarded| WH["Slack / Teams / CRM Webhooks"]
```

## 3. Security & Guardrails
- **Multi-Tenant RLS Isolation:** Authenticated Supabase users start with `0` accounts; Demo sandbox (`demo-public`) is strictly isolated.
- **Pre-LLM PII Redaction:** Regex-ordered guardrail strips emails, Indonesian NPWP/16-digit NIK, IPv4 addresses, and phone numbers before any BYOK API call.
- **SSRF Protection:** Both the Multi-URL scraper and live Webhook dispatcher reject `localhost`, private RFC1918/link-local IP ranges, and non-HTTP(S) schemes.
- **BYOK AES-256 Vault:** User LLM API keys are encrypted at rest via Fernet (SHA-256 derived master key) and returned masked in API responses.
