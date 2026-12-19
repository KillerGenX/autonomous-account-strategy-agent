# Free Cloud Deployment Guide — AccountPilot

AccountPilot runs on a **Rp 0 / $0 Free Cloud Stack** consistent with App #1 (`enterprise-rfp-architect`):

## 1. Shared Supabase Database (`enterprise-ai-suite`)
1. Open your existing Supabase project (`enterprise-ai-suite`).
2. Open **SQL Editor → New Query**.
3. Paste the full contents of [`docs/supabase_schema_agent.sql`](supabase_schema_agent.sql) and click **Run**.
4. Verify the 5 new RLS-enabled tables appear: `agent_accounts`, `agent_signals`, `agent_runs`, `agent_webhooks`, `agent_audit_logs`.

## 2. Backend Deployment — Hugging Face Spaces (Docker Free: 2 vCPU, 16 GB RAM)
1. Create a new **Docker Space** on Hugging Face Spaces (CPU Basic — Free).
2. Connect or push this repository (uses root `Dockerfile`, non-root UID `1000`, port `7860`).
3. Add Space **Variables / Secrets**:
   - `SUPABASE_URL`: `https://<your-project>.supabase.co`
   - `SUPABASE_PUBLISHABLE_KEY`: `sb_publishable_...`
   - `VAULT_MASTER_KEY`: *(same master key used in App #1 so shared BYOK keys decrypt seamlessly across both apps!)*
   - `CORS_ORIGINS`: `https://<your-pages-domain>.pages.dev`

## 3. Frontend Deployment — Cloudflare Pages (Free)
1. Connect GitHub repo `KillerGenX/autonomous-account-strategy-agent` to Cloudflare Pages.
2. Build settings:
   - **Root directory:** `frontend`
   - **Build command:** `npm run build`
   - **Build output directory:** `out`
3. Environment variables:
   - `NEXT_PUBLIC_API_BASE_URL`: `https://<your-hf-space>.hf.space`
   - `NEXT_PUBLIC_SUPABASE_URL`: `https://<your-project>.supabase.co`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`: `sb_publishable_...`
