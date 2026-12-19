import type {
  AccountRecord,
  AgentRunState,
  AuditLogEntry,
  AutomationStatus,
  CompanyProfile,
  CurrencyCode,
  ExecutionMode,
  OutputLanguage,
  PortfolioMetrics,
  SignalItem,
  SuiteSyncData,
  VaultSummary,
  WatchRule,
  WebhookChannel,
  WebhookConfig,
  WebhookDeliveryLog,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

function buildHeaders(token?: string | null, isJson = true): HeadersInit {
  const h: Record<string, string> = {};
  if (isJson) h["Content-Type"] = "application/json";
  if (token) h["Authorization"] = `Bearer ${token}`;
  return h;
}

async function req<T>(path: string, init: RequestInit = {}, token?: string | null): Promise<T> {
  const isForm = init.body instanceof FormData;
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...buildHeaders(token, !isForm),
      ...(init.headers || {}),
    },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export async function downloadFile(path: string, filename: string, token?: string | null): Promise<void> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: buildHeaders(token, false),
  });
  if (!res.ok) throw new Error(`Export failed (${res.status})`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function formatMoney(idr: number, currency: CurrencyCode = "IDR"): string {
  if (!idr) return currency === "IDR" ? "Rp 0" : "$0";
  if (currency === "USD") {
    const usd = idr / 16000;
    if (usd >= 1_000_000) return `$${(usd / 1_000_000).toFixed(2)}M`;
    if (usd >= 1_000) return `$${(usd / 1_000).toFixed(0)}K`;
    return `$${usd.toFixed(0)}`;
  }
  if (idr >= 1_000_000_000) return `Rp ${(idr / 1_000_000_000).toFixed(2)} M`;
  if (idr >= 1_000_000) return `Rp ${(idr / 1_000_000).toFixed(0)} Jt`;
  return `Rp ${idr.toLocaleString("id-ID")}`;
}

export const api = {
  health: (token?: string | null) => req<Record<string, unknown>>("/api/v1/health", {}, token),

  // Zero-Friction 1-Box Auto-Pilot Launchpad (supports optional PDF/DOCX/XLSX files!)
  autopilotLaunch: (
    payload: {
      target_prompt: string;
      notes?: string;
      website_url?: string;
      execution_mode: ExecutionMode;
      output_language: OutputLanguage;
      currency: CurrencyCode;
      watch_interval_hours: number;
      files?: File[];
    },
    token?: string | null,
  ) => {
    if (payload.files && payload.files.length > 0) {
      const fd = new FormData();
      fd.append("target_prompt", payload.target_prompt);
      fd.append("notes", payload.notes || "");
      fd.append("website_url", payload.website_url || "");
      fd.append("execution_mode", payload.execution_mode);
      fd.append("output_language", payload.output_language);
      fd.append("currency", payload.currency);
      fd.append("watch_interval_hours", String(payload.watch_interval_hours));
      payload.files.forEach((f) => fd.append("files", f));
      return req<{
        account: AccountRecord;
        profile: CompanyProfile;
        signals_added: number;
        run: AgentRunState;
        automation_rule: WatchRule;
      }>("/api/v1/autopilot/launch-with-files", { method: "POST", body: fd }, token);
    }
    return req<{
      account: AccountRecord;
      profile: CompanyProfile;
      signals_added: number;
      run: AgentRunState;
      automation_rule: WatchRule;
    }>("/api/v1/autopilot/launch", { method: "POST", body: JSON.stringify(payload) }, token);
  },

  listAccounts: (token?: string | null) =>
    req<{ accounts: AccountRecord[]; metrics: PortfolioMetrics }>("/api/v1/accounts", {}, token),

  getAccountDetail: (accountId: string, token?: string | null) =>
    req<{
      account: AccountRecord;
      signals: SignalItem[];
      runs: AgentRunState[];
      audit_logs: AuditLogEntry[];
      watch_rule?: WatchRule | null;
    }>(`/api/v1/accounts/${accountId}`, {}, token),

  deleteAccount: (accountId: string, token?: string | null) =>
    req<{ deleted: boolean }>(`/api/v1/accounts/${accountId}`, { method: "DELETE" }, token),

  webSearchSignals: (accountId: string, query: string, maxResults = 6, token?: string | null) =>
    req<{ new_count: number; message: string; signals: SignalItem[] }>(
      `/api/v1/accounts/${accountId}/signals/web-search`,
      { method: "POST", body: JSON.stringify({ query, max_results: maxResults, include_news_rss: true }) },
      token,
    ),

  scrapeUrlSignals: (accountId: string, urls: string[], token?: string | null) =>
    req<{ new_count: number; errors: Array<{ url: string; error: string }>; signals: SignalItem[] }>(
      `/api/v1/accounts/${accountId}/signals/scrape-urls`,
      { method: "POST", body: JSON.stringify({ urls }) },
      token,
    ),

  uploadFiles: (accountId: string, files: File[], token?: string | null) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return req<{ new_count: number; files_processed: string[]; signals: SignalItem[] }>(
      `/api/v1/accounts/${accountId}/signals/upload`,
      { method: "POST", body: fd },
      token,
    );
  },

  pasteIntel: (accountId: string, title: string, content: string, sourceType: "field_intel" | "document", token?: string | null) =>
    req<{ new_count: number; signals: SignalItem[] }>(
      `/api/v1/accounts/${accountId}/signals/paste`,
      { method: "POST", body: JSON.stringify({ title, content, source_type: sourceType }) },
      token,
    ),

  deleteSignal: (accountId: string, signalId: string, token?: string | null) =>
    req<{ deleted: boolean }>(`/api/v1/accounts/${accountId}/signals/${signalId}`, { method: "DELETE" }, token),

  watchlistScan: (accountId: string, token?: string | null) =>
    req<{
      account_id: string;
      company_name: string;
      new_signals_found: number;
      total_signals: number;
      strategy_refresh_recommended: boolean;
      summary: string;
      signals: SignalItem[];
    }>(`/api/v1/accounts/${accountId}/watchlist/scan`, { method: "POST" }, token),

  // Real Background Automation Engine
  automationStatus: (token?: string | null) => req<AutomationStatus>("/api/v1/automation/status", {}, token),

  setWatchSchedule: (
    accountId: string,
    payload: { interval_hours: number; auto_webhook_on_delta: boolean; auto_refresh_strategy?: boolean },
    token?: string | null,
  ) =>
    req<{ rule: WatchRule }>(
      `/api/v1/accounts/${accountId}/automation/schedule`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  triggerAutomationNow: (accountId: string, token?: string | null) =>
    req<{
      ok: boolean;
      account_id: string;
      company_name: string;
      new_signals_found: number;
      webhooks_fired: number;
      summary: string;
      next_run_at: string | null;
    }>(`/api/v1/accounts/${accountId}/automation/trigger-now`, { method: "POST" }, token),

  runAgent: (
    accountId: string,
    payload: {
      execution_mode: ExecutionMode;
      output_language: OutputLanguage;
      currency: CurrencyCode;
      incumbent_competitor?: string;
      focus_objective?: string;
      field_intel_override?: string;
      auto_osint?: boolean;
    },
    token?: string | null,
  ) =>
    req<{ run: AgentRunState; account: AccountRecord }>(
      `/api/v1/accounts/${accountId}/agent/run`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  hitlDecision: (
    accountId: string,
    runId: string,
    payload: {
      decision: "approve" | "revise" | "reject";
      reviewer_note?: string;
      field_intel_injection?: string;
      dispatch_webhooks?: boolean;
      webhook_ids?: string[];
    },
    token?: string | null,
  ) =>
    req<{ run: AgentRunState; decision: string; webhooks_dispatched?: number }>(
      `/api/v1/accounts/${accountId}/agent/runs/${runId}/hitl`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  handoffToRfp: (accountId: string, runId: string, token?: string | null) =>
    req<{
      account_id: string;
      rfp_project_id: string;
      synced_to_supabase: boolean;
      target_table: string;
      handoff_payload: Record<string, unknown>;
      message: string;
    }>(`/api/v1/accounts/${accountId}/runs/${runId}/handoff-rfp`, { method: "POST" }, token),

  listWebhooks: (token?: string | null) => req<{ webhooks: WebhookConfig[] }>("/api/v1/webhooks", {}, token),

  createWebhook: (
    payload: { name: string; channel: WebhookChannel; target_url: string; simulate_delivery: boolean },
    token?: string | null,
  ) => req<{ webhook: WebhookConfig }>("/api/v1/webhooks", { method: "POST", body: JSON.stringify(payload) }, token),

  deleteWebhook: (webhookId: string, token?: string | null) =>
    req<{ deleted: boolean }>(`/api/v1/webhooks/${webhookId}`, { method: "DELETE" }, token),

  dispatchWebhooksManual: (accountId: string, runId: string, token?: string | null) =>
    req<{ dispatched: number; deliveries: WebhookDeliveryLog[] }>(
      `/api/v1/accounts/${accountId}/runs/${runId}/webhooks/dispatch`,
      { method: "POST" },
      token,
    ),

  listAuditLogs: (accountId?: string, token?: string | null) =>
    req<{ audit_logs: AuditLogEntry[] }>(
      accountId ? `/api/v1/audit-logs?account_id=${encodeURIComponent(accountId)}` : "/api/v1/audit-logs",
      {},
      token,
    ),

  suiteSync: (token?: string | null) => req<SuiteSyncData>("/api/v1/suite/sync", {}, token),
  getVault: (token?: string | null) => req<VaultSummary>("/api/v1/vault", {}, token),
  saveVault: (payload: Record<string, unknown>, token?: string | null) =>
    req<VaultSummary>("/api/v1/vault", { method: "POST", body: JSON.stringify(payload) }, token),
  clearVault: (token?: string | null) => req<{ cleared: boolean }>("/api/v1/vault", { method: "DELETE" }, token),
};
