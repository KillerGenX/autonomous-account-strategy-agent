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
  Zap,
} from "lucide-react";
import type {
  AccountRecord,
  AuditLogEntry,
  AutomationStatus,
  WebhookChannel,
  WebhookConfig,
} from "@/lib/types";

interface WatchlistWebhooksViewProps {
  accounts: AccountRecord[];
  automation: AutomationStatus | null;
  webhooks: WebhookConfig[];
  auditLogs: AuditLogEntry[];
  onCreateWebhook: (payload: {
    name: string;
    channel: WebhookChannel;
    target_url: string;
    simulate_delivery: boolean;
  }) => Promise<void>;
  onDeleteWebhook: (webhookId: string) => Promise<void>;
  onUpdateSchedule: (accountId: string, intervalHours: number) => Promise<void>;
  onTriggerAutomation: (accountId: string) => Promise<void>;
  onSelectAccount: (accountId: string) => void;
}

export default function WatchlistWebhooksView({
  accounts,
  automation,
  webhooks,
  auditLogs,
  onCreateWebhook,
  onDeleteWebhook,
  onUpdateSchedule,
  onTriggerAutomation,
  onSelectAccount,
}: WatchlistWebhooksViewProps) {
  const [name, setName] = useState("");
  const [channel, setChannel] = useState<WebhookChannel>("slack");
  const [targetUrl, setTargetUrl] = useState("https://hooks.sandbox.local/enterprise-deals");
  const [simulate, setSimulate] = useState(true);
  const [saving, setSaving] = useState(false);
  const [triggeringId, setTriggeringId] = useState<string | null>(null);

  const ruleMap = new Map((automation?.rules || []).map((r) => [r.account_id, r]));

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
        <h1 className="text-2xl font-bold tracking-tight">Automation Command Center</h1>
        <p className="mt-1 text-sm text-[var(--text-muted)]">
          Live background Watchlist Scheduler + real outbound webhooks (Slack, Teams, Discord, n8n/Zapier, &amp; CRM Deal Sync).
        </p>
      </div>

      {/* Live Scheduler Engine Status Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/5 p-4">
          <div className="flex items-center gap-2 text-xs font-semibold text-emerald-500">
            <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            Background Scheduler Engine
          </div>
          <div className="mt-1.5 text-xl font-bold">{automation?.engine_running ? "ACTIVE" : "STANDBY"}</div>
          <p className="text-[11px] text-[var(--text-muted)]">Autonomous asyncio worker polling due accounts</p>
        </div>
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
          <div className="text-xs font-medium text-[var(--text-muted)]">Active Monitored Accounts</div>
          <div className="mt-1.5 text-xl font-bold">{automation?.active_schedules ?? 0}</div>
          <p className="text-[11px] text-[var(--text-muted)]">Auto-detecting breaking news &amp; triggers</p>
        </div>
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
          <div className="text-xs font-medium text-[var(--text-muted)]">Autonomous Jobs Executed</div>
          <div className="mt-1.5 text-xl font-bold text-emerald-500">{automation?.total_autonomous_runs ?? 0}</div>
          <p className="text-[11px] text-[var(--text-muted)]">OSINT scans + auto-alert dispatches</p>
        </div>
      </div>

      {/* Section 1: Watchlist Schedules */}
      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Zap className="h-4 w-4 text-emerald-500" />
            <h2 className="text-sm font-semibold">Per-Account Auto-Watchlist Schedule</h2>
          </div>
          <span className="text-xs text-[var(--text-muted)]">{accounts.length} account(s)</span>
        </div>

        {accounts.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">Launch an account from the 1-Box Auto-Pilot first.</p>
        ) : (
          <div className="divide-y divide-[var(--border-subtle)]">
            {accounts.map((acc) => {
              const rule = ruleMap.get(acc.account_id);
              return (
                <div key={acc.account_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div onClick={() => onSelectAccount(acc.account_id)} className="cursor-pointer hover:text-emerald-500 transition">
                    <div className="flex items-center gap-2 text-sm font-medium">
                      {acc.company_name}
                      {acc.delta_signal_count > 0 && (
                        <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                          +{acc.delta_signal_count} delta
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-[var(--text-muted)]">
                      {rule?.last_result_summary || "Ready to monitor"}
                      {rule?.next_run_at && ` · Next: ${new Date(rule.next_run_at).toLocaleString()}`}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <select
                      value={rule?.interval_hours ?? 24}
                      onChange={(e) => onUpdateSchedule(acc.account_id, Number(e.target.value))}
                      className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-1.5 text-xs"
                    >
                      <option value={6}>Every 6h</option>
                      <option value={24}>Daily (24h)</option>
                      <option value={168}>Weekly</option>
                      <option value={0}>Paused</option>
                    </select>
                    <button
                      onClick={async () => {
                        setTriggeringId(acc.account_id);
                        try {
                          await onTriggerAutomation(acc.account_id);
                        } finally {
                          setTriggeringId(null);
                        }
                      }}
                      disabled={triggeringId === acc.account_id}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-600"
                    >
                      {triggeringId === acc.account_id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radar className="h-3.5 w-3.5" />}
                      Trigger Now
                    </button>
                  </div>
                </div>
              );
            })}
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
            <h2 className="text-sm font-semibold">Connect Webhook / n8n / CRM</h2>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Destination Name</label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. n8n Enterprise Deal Flow / Slack #presales"
              className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Format</label>
              <select
                value={channel}
                onChange={(e) => setChannel(e.target.value as WebhookChannel)}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm"
              >
                <option value="slack">Slack Blocks</option>
                <option value="teams">Microsoft Teams</option>
                <option value="discord">Discord Embed</option>
                <option value="n8n">n8n / Make / Zapier</option>
                <option value="crm">CRM Deal Sync JSON</option>
                <option value="custom">Custom HTTP</option>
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
                Sandbox Dry-Run
              </label>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Webhook URL</label>
            <input
              required
              value={targetUrl}
              onChange={(e) => setTargetUrl(e.target.value)}
              placeholder="https://hooks.slack.com/... or https://your-n8n.app/webhook/..."
              className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 font-mono text-xs"
            />
            <p className="mt-1 text-[11px] text-[var(--text-muted)]">
              Uncheck Sandbox Dry-Run &amp; paste a real Slack/Discord/n8n URL for live outbound HTTP POST delivery.
            </p>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-600"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Register Automation Endpoint
          </button>
        </form>

        <div className="lg:col-span-7 space-y-4 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Connected Endpoints ({webhooks.length})</h2>
            <span className="inline-flex items-center gap-1 text-[11px] text-emerald-500">
              <ShieldCheck className="h-3.5 w-3.5" /> SSRF Guarded
            </span>
          </div>

          {webhooks.length === 0 ? (
            <p className="py-6 text-center text-xs text-[var(--text-muted)]">
              No webhooks registered yet. Connect Slack, Discord, Teams, n8n, or CRM on the left.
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
                      <span className="rounded-md bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)]">
                        {wh.simulate_delivery ? "Sandbox" : "LIVE POST"}
                      </span>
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

      {/* Audit Stream */}
      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
        <div className="flex items-center gap-2 mb-3">
          <Activity className="h-4 w-4 text-emerald-500" />
          <h2 className="text-sm font-semibold">Live Automation &amp; Agent Audit Stream</h2>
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
