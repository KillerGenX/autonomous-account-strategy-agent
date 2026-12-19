-- ============================================================================
-- Supabase Shared Suite Schema — APP #2: AccountPilot
-- Autonomous Enterprise Account Strategy Agent
--
-- Safe to execute inside the SAME `enterprise-ai-suite` Supabase project used
-- by App #1 (`enterprise-rfp-architect`). Shares `auth.users`, `user_credentials`,
-- `product_catalog`, `kb_documents`, and `rfp_projects` (for 1-click handoff).
--
-- Paste into Supabase Dashboard -> SQL Editor -> Run.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Target Enterprise Accounts
-- ----------------------------------------------------------------------------
create table if not exists public.agent_accounts (
  account_id text primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  company_name text not null,
  industry text not null default 'Banking & Financial Services',
  website_url text not null default '',
  objective text not null default '',
  incumbent_competitor text not null default '',
  output_language text not null default 'id',
  currency text not null default 'IDR',
  watchlist_enabled boolean not null default true,
  notes text not null default '',
  last_scanned_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.agent_accounts enable row level security;

drop policy if exists "Users manage own agent_accounts" on public.agent_accounts;
create policy "Users manage own agent_accounts"
  on public.agent_accounts
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create index if not exists idx_agent_accounts_user_updated
  on public.agent_accounts (user_id, updated_at desc);

-- ----------------------------------------------------------------------------
-- 2. Verified Multi-Source OSINT & Document Signals (Evidence Traceability)
-- ----------------------------------------------------------------------------
create table if not exists public.agent_signals (
  account_id text not null references public.agent_accounts (account_id) on delete cascade,
  signal_id text not null,
  user_id uuid not null references auth.users (id) on delete cascade,
  source_type text not null,
  category text not null default 'pain_point',
  is_delta boolean not null default false,
  payload_json jsonb not null,
  created_at timestamptz not null default now(),
  primary key (account_id, signal_id)
);

alter table public.agent_signals enable row level security;

drop policy if exists "Users manage own agent_signals" on public.agent_signals;
create policy "Users manage own agent_signals"
  on public.agent_signals
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 3. Versioned LangGraph Multi-Agent Runs & HITL Checkpoints
-- ----------------------------------------------------------------------------
create table if not exists public.agent_runs (
  run_id text primary key,
  account_id text not null references public.agent_accounts (account_id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  version int not null default 1,
  status text not null default 'WAITING_APPROVAL',
  readiness_score int not null default 0,
  total_opportunity_idr numeric(18, 2) not null default 0,
  payload_json jsonb not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.agent_runs enable row level security;

drop policy if exists "Users manage own agent_runs" on public.agent_runs;
create policy "Users manage own agent_runs"
  on public.agent_runs
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create index if not exists idx_agent_runs_account_version
  on public.agent_runs (account_id, version desc);

-- ----------------------------------------------------------------------------
-- 4. Webhook Automation Destinations (Slack / Teams / CRM / Custom)
-- ----------------------------------------------------------------------------
create table if not exists public.agent_webhooks (
  webhook_id text primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  name text not null,
  channel text not null default 'slack',
  target_url text not null,
  simulate_delivery boolean not null default true,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

alter table public.agent_webhooks enable row level security;

drop policy if exists "Users manage own agent_webhooks" on public.agent_webhooks;
create policy "Users manage own agent_webhooks"
  on public.agent_webhooks
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 5. Immutable Autonomous Agent Audit Trail
-- ----------------------------------------------------------------------------
create table if not exists public.agent_audit_logs (
  log_id text primary key,
  account_id text not null,
  run_id text not null default '',
  user_id uuid not null references auth.users (id) on delete cascade,
  actor text not null,
  action text not null,
  detail text not null,
  timestamp timestamptz not null default now()
);

alter table public.agent_audit_logs enable row level security;

drop policy if exists "Users manage own agent_audit_logs" on public.agent_audit_logs;
create policy "Users manage own agent_audit_logs"
  on public.agent_audit_logs
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create index if not exists idx_agent_audit_user_time
  on public.agent_audit_logs (user_id, timestamp desc);

-- ----------------------------------------------------------------------------
-- 6. Seller Company Profile (`My Company` — Shared across App #1–#4!)
-- ----------------------------------------------------------------------------
create table if not exists public.seller_profiles (
  user_id uuid primary key references auth.users (id) on delete cascade,
  company_name text not null default '',
  business_unit text not null default '',
  payload_json jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

alter table public.seller_profiles enable row level security;

drop policy if exists "Users manage own seller_profiles" on public.seller_profiles;
create policy "Users manage own seller_profiles"
  on public.seller_profiles
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 7. Cumulative AI Learning Memory ("Every input makes the AI smarter")
-- ----------------------------------------------------------------------------
create table if not exists public.agent_memory (
  memory_id text primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  account_id text not null default '',
  company_name text not null default '',
  industry text not null default '',
  memory_type text not null default 'field_intel',
  summary text not null,
  detail_json jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table public.agent_memory enable row level security;

drop policy if exists "Users manage own agent_memory" on public.agent_memory;
create policy "Users manage own agent_memory"
  on public.agent_memory
  for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create index if not exists idx_agent_memory_user_time
  on public.agent_memory (user_id, created_at desc);
