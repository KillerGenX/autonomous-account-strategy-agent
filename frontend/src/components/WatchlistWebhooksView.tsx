"use client";

import React, { useState } from "react";
import {
  Webhook,
  Plus,
  Trash2,
  Radar,
  ShieldCheck,
  Loader2,
  Clock,
  Activity,
} from "lucide-react";
import type { AccountRecord, AuditLogEntry, WebhookConfig } from "@/lib/types";

interface WatchlistWebhooksViewProps {
  accounts: AccountRecord[];
  webhooks: WebhookConfig[];
  auditLogs: AuditLogEntry[];
  onCreateWebhook: (payload: {
    name: string;
    channel: "slack" | "teams" | "crm" | "custom";
    target_url: string;
    simulate_delivery: boolean;
  }) => Promise<void>;
  onDeleteWebhook: (webhookId: string) => Promise<void>;
  onScanAccount: (accountId: string) => Promise<void>;
  onSelectAccount: (accountId: string) => void;
}

export default function WatchlistWebhooksView({
  accounts,
  webhooks,
  auditLogs,
  onCreateWebhook,
  onDeleteWebhook,
  onScanAccount,
  onSelectAccount,
}: WatchlistWebhooksViewProps) {
  const [name, setName] = useState("");
  const [channel, setChannel] = useState<"slack" | "teams" | "crm" | "custom">("slack");
  const [targetUrl, setTargetUrl] = useState("https://hooks.sandbox.local/enterprise-deals");
  const [simulate, setSimulate] = useState(true);
  const [saving, setSaving] = useState(false);
  const [scanningId, setScanningId] = useState<string | null>(null);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    try {
      await onCreateWebhook({
        name: name.trim(),
        channel,
        target_url: targetUrl.trim(),
        simulate_delivery: simulate,
      });
      setName("");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Watchlist &amp; Webhook Automation</h1>
        <p className="mt-1 text-sm text-[var(--text-muted)]">
          Monitor target accounts for delta OSINT triggers and configure automated Slack, Teams, or CRM webhook dispatch upon HITL approval.
        </p>
      </div>

      {/* Section 1: Watchlist Accounts */}
      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Radar className="h-4 w-4 text-emerald-500" />
            <h2 className="text-sm font-semibold">Autonomous Signal Watchlist</h2>
          </div>
          <span className="text-xs text-[var(--text-muted)]">{accounts.length} tracked account(s)</span>
        </div>

        {accounts.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">No accounts in watchlist yet. Add a target account first.</p>
        ) : (
          <div className="divide-y divide-[var(--border-subtle)]">
            {accounts.map((acc) => (
              <div key={acc.account_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div
                  onClick={() => onSelectAccount(acc.account_id)}
                  className="cursor-pointer hover:text-emerald-500 transition"
                >
                  <div className="flex items-center gap-2 text-sm font-medium">
                    {acc.company_name}
                    {acc.delta_signal_count > 0 && (
                      <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                        +{acc.delta_signal_count} delta
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-[var(--text-muted)]">
                    {acc.industry} · {acc.signal_count} signals · Last scan:{" "}
                    {acc.last_scanned_at ? new Date(acc.last_scanned_at).toLocaleString() : "Never"}
                  </div>
                </div>
                <button
                  onClick={async () => {
                    setScanningId(acc.account_id);
                    try {
                      await onScanAccount(acc.account_id);
                    } finally {
                      setScanningId(null);
                    }
                  }}
                  disabled={scanningId === acc.account_id}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-medium transition hover:border-emerald-500 hover:text-emerald-500"
                >
                  {scanningId === acc.account_id ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Radar className="h-3.5 w-3.5" />
                  )}
                  Scan Delta Signals
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Section 2: Webhook Endpoints */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form
          onSubmit={handleAdd}
          className="lg:col-span-5 space-y-4 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5"
        >
          <div className="flex items-center gap-2">
            <Webhook className="h-4 w-4 text-emerald-500" />
            <h2 className="text-sm font-semibold">Add Webhook Destination</h2>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Webhook Name</label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Slack #b2b-solution-architects"
              className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Channel Format</label>
              <select
                value={channel}
                onChange={(e) => setChannel(e.target.value as "slack" | "teams" | "crm" | "custom")}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
              >
                <option value="slack">Slack Blocks</option>
                <option value="teams">Microsoft Teams</option>
                <option value="crm">CRM Deal Sync JSON</option>
                <option value="custom">Custom Webhook</option>
              </select>
            </div>
            <div className="flex items-end pb-1">
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[var(--text-secondary)]">
                <input
                  type="checkbox"
                  checked={simulate}
                  onChange={(e) => setSimulate(e.target.checked)}
                  className="h-4 w-4 accent-emerald-500"
                />
                Safe Sandbox Mode
              </label>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Target Webhook URL</label>
            <input
              required
              value={targetUrl}
              onChange={(e) => setTargetUrl(e.target.value)}
              placeholder="https://hooks.slack.com/services/..."
              className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 font-mono text-xs focus:border-emerald-500 focus:outline-none"
            />
            <p className="mt-1 text-[11px] text-[var(--text-muted)]">
              Protected by SSRF guardrail (private/localhost URLs are automatically blocked in live delivery).
            </p>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-600 disabled:opacity-60"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Register Webhook
          </button>
        </form>

        <div className="lg:col-span-7 space-y-4 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Configured Destinations ({webhooks.length})</h2>
            <span className="inline-flex items-center gap-1 text-[11px] text-emerald-500">
              <ShieldCheck className="h-3.5 w-3.5" /> HITL-Gated Dispatch
            </span>
          </div>

          {webhooks.length === 0 ? (
            <p className="py-6 text-center text-xs text-[var(--text-muted)]">
              No webhooks configured yet. Add a Slack, Teams, or CRM endpoint on the left.
            </p>
          ) : (
            <div className="space-y-2.5">
              {webhooks.map((wh) => (
                <div
                  key={wh.webhook_id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-500">
                        {wh.channel}
                      </span>
                      <span className="truncate text-sm font-medium">{wh.name}</span>
                      {wh.simulate_delivery && (
                        <span className="rounded-md bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)]">
                          Sandbox
                        </span>
                      )}
                    </div>
                    <div className="mt-1 truncate font-mono text-[11px] text-[var(--text-muted)]">{wh.target_url}</div>
                  </div>
                  <button
                    onClick={() => onDeleteWebhook(wh.webhook_id)}
                    className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-rose-500/10 hover:text-rose-500"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Section 3: Global Audit Stream */}
      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
        <div className="flex items-center gap-2 mb-3">
          <Activity className="h-4 w-4 text-emerald-500" />
          <h2 className="text-sm font-semibold">Recent Autonomous Agent Audit Stream</h2>
        </div>
        {auditLogs.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">No audit events recorded yet.</p>
        ) : (
          <div className="max-h-72 overflow-y-auto divide-y divide-[var(--border-subtle)]">
            {auditLogs.slice(0, 20).map((log) => (
              <div key={log.log_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                <div className="flex items-center gap-2.5">
                  <span className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-500">
                    {log.action}
                  </span>
                  <span className="text-[var(--text-secondary)]">{log.detail}</span>
                </div>
                <span className="inline-flex items-center gap-1 text-[11px] text-[var(--text-muted)]">
                  <Clock className="h-3 w-3" /> {new Date(log.timestamp).toLocaleTimeString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
