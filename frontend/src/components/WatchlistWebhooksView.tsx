"use client";

import React, { useState } from "react";
import { Plus, Trash2, Radar, Loader2 } from "lucide-react";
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
      <h1 className="text-[24px] font-semibold tracking-[-0.025em] text-[var(--text-primary)]">Automation</h1>

      {/* 3 Status Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="surface-card p-5">
          <div className="flex items-center gap-2 text-[12.5px] font-medium text-[var(--text-muted)]">
            <span
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: automation?.engine_running ? "var(--status-ok)" : "var(--text-muted)" }}
            />
            Scheduler
          </div>
          <div className="mt-1.5 text-[22px] font-semibold">{automation?.engine_running ? "Active" : "Standby"}</div>
        </div>
        <div className="surface-card p-5">
          <div className="text-[12.5px] font-medium text-[var(--text-muted)]">Monitored accounts</div>
          <div className="mt-1.5 tabular-nums text-[22px] font-semibold">{automation?.active_schedules ?? 0}</div>
        </div>
        <div className="surface-card p-5">
          <div className="text-[12.5px] font-medium text-[var(--text-muted)]">Auto runs completed</div>
          <div className="mt-1.5 tabular-nums text-[22px] font-semibold text-[var(--accent-strong)]">
            {automation?.total_autonomous_runs ?? 0}
          </div>
        </div>
      </div>

      {/* Account Schedules */}
      <section className="surface-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-[var(--border-hairline)] px-5 py-3.5">
          <h2 className="text-[14px] font-semibold">Watchlist schedules</h2>
          <span className="tabular-nums font-mono text-[12px] text-[var(--text-muted)]">{accounts.length}</span>
        </div>

        {accounts.length === 0 ? (
          <p className="px-5 py-8 text-center text-[13px] text-[var(--text-muted)]">No accounts to monitor yet.</p>
        ) : (
          <div className="divide-y divide-[var(--border-hairline)]">
            {accounts.map((acc) => {
              const rule = ruleMap.get(acc.account_id);
              return (
                <div key={acc.account_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
                  <button type="button" onClick={() => onSelectAccount(acc.account_id)} className="text-left hover:underline">
                    <div className="font-semibold text-[var(--text-primary)]">{acc.company_name}</div>
                    <div className="text-[12px] text-[var(--text-muted)]">
                      {rule?.last_result_summary || "Ready"}
                    </div>
                  </button>
                  <div className="flex items-center gap-2">
                    <select
                      value={rule?.interval_hours ?? 24}
                      onChange={(e) => onUpdateSchedule(acc.account_id, Number(e.target.value))}
                      className="h-8 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2.5 text-[12.5px]"
                    >
                      <option value={6}>Every 6h</option>
                      <option value={24}>Daily</option>
                      <option value={168}>Weekly</option>
                      <option value={0}>Paused</option>
                    </select>
                    <button
                      type="button"
                      onClick={async () => {
                        setTriggeringId(acc.account_id);
                        try {
                          await onTriggerAutomation(acc.account_id);
                        } finally {
                          setTriggeringId(null);
                        }
                      }}
                      disabled={triggeringId === acc.account_id}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#10B981] px-3 text-[12.5px] font-medium text-white hover:bg-[#059669]"
                    >
                      {triggeringId === acc.account_id ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Radar className="h-3.5 w-3.5" />
                      )}
                      Scan now
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Webhooks */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <form onSubmit={handleAdd} className="surface-card space-y-3.5 p-5 lg:col-span-5">
          <h2 className="text-[14px] font-semibold">Add webhook</h2>
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Name (e.g. Slack #deals)"
            className="h-9 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-3 text-[13px]"
          />
          <div className="grid grid-cols-2 gap-3">
            <select
              value={channel}
              onChange={(e) => setChannel(e.target.value as WebhookChannel)}
              className="h-9 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2.5 text-[13px]"
            >
              <option value="slack">Slack</option>
              <option value="teams">Teams</option>
              <option value="discord">Discord</option>
              <option value="n8n">n8n / Zapier</option>
              <option value="crm">CRM JSON</option>
              <option value="custom">Custom HTTP</option>
            </select>
            <label className="inline-flex cursor-pointer items-center gap-2 text-[12.5px] text-[var(--text-secondary)]">
              <input
                type="checkbox"
                checked={simulate}
                onChange={(e) => setSimulate(e.target.checked)}
                className="h-4 w-4 accent-[#10B981]"
              />
              Test mode
            </label>
          </div>
          <input
            required
            value={targetUrl}
            onChange={(e) => setTargetUrl(e.target.value)}
            placeholder="https://hooks.slack.com/..."
            className="h-9 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-3 font-mono text-[12px]"
          />
          <button
            type="submit"
            disabled={saving}
            className="inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-lg bg-[#10B981] text-[13px] font-medium text-white hover:bg-[#059669]"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Connect
          </button>
        </form>

        <div className="surface-card overflow-hidden lg:col-span-7">
          <div className="border-b border-[var(--border-hairline)] px-5 py-3.5 text-[14px] font-semibold">
            Connected ({webhooks.length})
          </div>
          {webhooks.length === 0 ? (
            <p className="px-5 py-10 text-center text-[13px] text-[var(--text-muted)]">No webhooks yet.</p>
          ) : (
            <div className="divide-y divide-[var(--border-hairline)]">
              {webhooks.map((wh) => (
                <div key={wh.webhook_id} className="flex items-center justify-between gap-3 px-5 py-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-[var(--accent-soft)] px-2 py-0.5 font-mono text-[11px] font-medium text-[var(--accent-strong)]">
                        {wh.channel}
                      </span>
                      <span className="truncate font-medium">{wh.name}</span>
                    </div>
                    <div className="mt-0.5 truncate font-mono text-[11.5px] text-[var(--text-muted)]">
                      {wh.target_url}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onDeleteWebhook(wh.webhook_id)}
                    className="rounded-lg p-1.5 text-[var(--text-muted)] hover:text-[var(--status-danger)]"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Activity */}
      <section className="surface-card overflow-hidden">
        <div className="border-b border-[var(--border-hairline)] px-5 py-3.5 text-[14px] font-semibold">Activity log</div>
        {auditLogs.length === 0 ? (
          <p className="px-5 py-8 text-center text-[13px] text-[var(--text-muted)]">No activity yet.</p>
        ) : (
          <div className="max-h-64 divide-y divide-[var(--border-hairline)] overflow-y-auto text-[12.5px]">
            {auditLogs.slice(0, 15).map((log) => (
              <div key={log.log_id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-2.5">
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-[11px] font-medium text-[var(--accent-strong)]">{log.action}</span>
                  <span className="text-[var(--text-secondary)]">{log.detail}</span>
                </div>
                <span className="tabular-nums font-mono text-[11px] text-[var(--text-muted)]">
                  {new Date(log.timestamp).toLocaleTimeString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
