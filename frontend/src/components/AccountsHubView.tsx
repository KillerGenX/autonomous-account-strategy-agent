"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Search,
  ArrowRight,
  Paperclip,
  LayoutGrid,
  List,
  Trash2,
  Radar,
  Loader2,
  FileText,
  X,
  Check,
  ArrowUpRight,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  Tooltip,
  Cell,
} from "recharts";
import type {
  AccountRecord,
  AutomationStatus,
  CurrencyCode,
  ExecutionMode,
  OutputLanguage,
  PortfolioMetrics,
} from "@/lib/types";
import { companyMonogram, formatMoney, type StreamProgressEvent } from "@/lib/api";

interface AccountsHubViewProps {
  accounts: AccountRecord[];
  metrics: PortfolioMetrics;
  automation: AutomationStatus | null;
  loading: boolean;
  isDemo: boolean;
  hasByokKey: boolean;
  activeModelLabel?: string;
  onOpenVault?: () => void;
  onSelectAccount: (accountId: string) => void;
  onAutopilotLaunch: (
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
    onStreamEvent?: (evt: StreamProgressEvent) => void,
  ) => Promise<void>;
  onDeleteAccount: (accountId: string) => Promise<void>;
  onTriggerAutomation: (accountId: string) => Promise<void>;
}

const STREAM_STEPS: Array<{ id: string; label: string }> = [
  { id: "intake", label: "Sources" },
  { id: "harvester", label: "Agent 1 · KYC" },
  { id: "strategist", label: "Agent 2 · Strategy" },
  { id: "redteam", label: "Agent 3 · Red-Team" },
  { id: "deck", label: "Agent 4 · Deck" },
];

function shortSector(industry: string): string {
  const low = industry.toLowerCase();
  if (low.includes("bank") || low.includes("fin")) return "Banking";
  if (low.includes("mining") || low.includes("energi")) return "Energy & Mining";
  if (low.includes("manufactur") || low.includes("pulp")) return "Manufacturing";
  if (low.includes("health") || low.includes("hospital")) return "Healthcare";
  if (low.includes("logistic") || low.includes("port")) return "Logistics";
  if (low.includes("retail") || low.includes("fmcg")) return "Retail";
  if (low.includes("public") || low.includes("bumn")) return "Public Sector";
  return "Enterprise";
}

function monogramTone(industry: string): { bg: string; fg: string } {
  const low = industry.toLowerCase();
  if (low.includes("bank") || low.includes("fin")) return { bg: "rgba(37, 99, 235, 0.12)", fg: "#2563EB" };
  if (low.includes("mining") || low.includes("energi")) return { bg: "rgba(217, 119, 6, 0.14)", fg: "#D97706" };
  if (low.includes("manufactur") || low.includes("pulp")) return { bg: "rgba(16, 185, 129, 0.14)", fg: "#059669" };
  if (low.includes("health") || low.includes("hospital")) return { bg: "rgba(13, 148, 136, 0.14)", fg: "#0D9488" };
  return { bg: "rgba(79, 70, 229, 0.12)", fg: "#4F46E5" };
}

function statusPill(status: string): { bg: string; fg: string; label: string } {
  if (status === "COMPLETED" || status === "APPROVED") {
    return { bg: "var(--status-ok-bg)", fg: "var(--status-ok)", label: "Approved" };
  }
  if (status === "WAITING_APPROVAL") {
    return { bg: "var(--status-warn-bg)", fg: "var(--status-warn)", label: "Pending" };
  }
  if (status === "REJECTED") {
    return { bg: "var(--status-danger-bg)", fg: "var(--status-danger)", label: "Rejected" };
  }
  return { bg: "var(--bg-subtle)", fg: "var(--text-muted)", label: "Draft" };
}

function riskPill(risk?: string | null): { bg: string; fg: string; label: string } {
  if (risk === "Low Risk") return { bg: "var(--status-ok-bg)", fg: "var(--status-ok)", label: "Low" };
  if (risk === "Moderate Risk") return { bg: "var(--status-warn-bg)", fg: "var(--status-warn)", label: "Moderate" };
  if (risk === "High Scrutiny") return { bg: "var(--status-danger-bg)", fg: "var(--status-danger)", label: "High" };
  return { bg: "var(--bg-subtle)", fg: "var(--text-muted)", label: "Unverified" };
}

function scoreColor(score: number | null): string {
  if (score === null) return "var(--text-muted)";
  if (score >= 80) return "var(--status-ok)";
  if (score >= 62) return "var(--chart-amber)";
  return "var(--chart-rose)";
}

export default function AccountsHubView({
  accounts,
  metrics,
  automation,
  loading,
  isDemo,
  hasByokKey,
  activeModelLabel,
  onOpenVault,
  onSelectAccount,
  onAutopilotLaunch,
  onDeleteAccount,
  onTriggerAutomation,
}: AccountsHubViewProps) {
  const [prompt, setPrompt] = useState("");
  const execMode: ExecutionMode = isDemo ? "free_python" : "live_byok";
  const [language, setLanguage] = useState<OutputLanguage>("id");
  const [currency, setCurrency] = useState<CurrencyCode>("IDR");
  const [watchHours, setWatchHours] = useState(24);
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [showOptions, setShowOptions] = useState(false);

  const [launching, setLaunching] = useState(false);
  const [launchError, setLaunchError] = useState<string | null>(null);
  const [liveElapsed, setLiveElapsed] = useState(0);
  const [stepStates, setStepStates] = useState<Record<string, "running" | "done">>({});
  const [liveLogs, setLiveLogs] = useState<Array<{ msg: string; detail?: string; sec?: number }>>([]);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "waiting" | "approved" | "idle">("all");
  const [viewMode, setViewMode] = useState<"table" | "grid">("table");
  const [scanningId, setScanningId] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!launching) return;
    const t0 = Date.now();
    const timer = setInterval(() => {
      setLiveElapsed(Math.round((Date.now() - t0) / 100) / 10);
    }, 500);
    return () => clearInterval(timer);
  }, [launching]);

  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) {
      inputRef.current?.focus();
      return;
    }
    if (launching) return;
    setLaunching(true);
    setLaunchError(null);
    setLiveElapsed(0);
    setStepStates({ intake: "running" });
    setLiveLogs([{ msg: `Memulai analisis live untuk "${prompt.trim()}"...`, sec: 0 }]);
    try {
      await onAutopilotLaunch(
        {
          target_prompt: prompt.trim(),
          notes: notes.trim(),
          website_url: websiteUrl.trim(),
          execution_mode: execMode,
          output_language: language,
          currency,
          watch_interval_hours: watchHours,
          files,
        },
        (evt) => {
          if (evt.elapsed_s !== undefined) setLiveElapsed(evt.elapsed_s);
          if (evt.type === "progress" && evt.step) {
            const normStep = evt.step === "strategist_rev" ? "strategist" : evt.step;
            setStepStates((prev) => ({
              ...prev,
              [normStep]: evt.status === "done" ? "done" : "running",
            }));
            if (evt.message) {
              setLiveLogs((prev) => [
                ...prev.slice(-6),
                { msg: evt.message || "", detail: evt.detail, sec: evt.elapsed_s },
              ]);
            }
          }
        },
      );
      setPrompt("");
      setNotes("");
      setWebsiteUrl("");
      setFiles([]);
      setShowOptions(false);
    } catch (err) {
      setLaunchError(err instanceof Error ? err.message : "Live AI analysis failed.");
    } finally {
      setLaunching(false);
    }
  };

  const filtered = accounts.filter((a) => {
    const q = search.trim().toLowerCase();
    const matchesQ =
      !q ||
      a.company_name.toLowerCase().includes(q) ||
      a.industry.toLowerCase().includes(q) ||
      a.objective.toLowerCase().includes(q);
    if (!matchesQ) return false;
    if (statusFilter === "waiting") return a.latest_run_status === "WAITING_APPROVAL";
    if (statusFilter === "approved") return a.latest_run_status === "COMPLETED" || a.latest_run_status === "APPROVED";
    if (statusFilter === "idle") return a.latest_run_status === "IDLE";
    return true;
  });

  // Real data for Pipeline Bar Chart
  const pipelineChartData = useMemo(
    () =>
      accounts.slice(0, 6).map((a) => ({
        name: a.company_name.replace(/^PT\s+/i, "").split(" ").slice(0, 2).join(" "),
        value: Number((a.latest_opportunity_idr / 1_000_000_000).toFixed(2)),
        accountId: a.account_id,
      })),
    [accounts],
  );

  // Real Stage Breakdown for SVG Donut
  const stageStats = useMemo(() => {
    let approved = 0;
    let pending = 0;
    let draft = 0;
    for (const a of accounts) {
      if (a.latest_run_status === "COMPLETED" || a.latest_run_status === "APPROVED") approved++;
      else if (a.latest_run_status === "WAITING_APPROVAL") pending++;
      else draft++;
    }
    const total = Math.max(1, approved + pending + draft);
    return { approved, pending, draft, total, count: accounts.length };
  }, [accounts]);

  // SVG Ring Math (Readiness Gauge)
  const readiness = metrics.avg_readiness_score ?? 0;
  const ringR = 40;
  const ringC = 2 * Math.PI * ringR;
  const ringDash = ringC * (1 - readiness / 100);

  // SVG Donut Math (Stages)
  const donutR = 34;
  const donutC = 2 * Math.PI * donutR;
  const segApproved = (stageStats.approved / stageStats.total) * donutC;
  const segPending = (stageStats.pending / stageStats.total) * donutC;
  const segDraft = (stageStats.draft / stageStats.total) * donutC;

  const presets = [
    { label: "Bank Mandiri", value: "PT Bank Mandiri — Sovereign Cloud & SOC" },
    { label: "April Asia", value: "April Asia — Private LTE" },
    { label: "RS Siloam", value: "RS Siloam — Multi-Hospital SD-WAN" },
    { label: "Pertamina", value: "PT Pertamina — Hybrid Edge" },
  ];

  return (
    <div className="space-y-6">
      {/* Crisp Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[24px] font-semibold tracking-[-0.025em] text-[var(--text-primary)]">Accounts</h1>
        <div className="inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1 text-[12px] text-[var(--text-secondary)]">
          <span
            className="h-2 w-2 rounded-full"
            style={{ backgroundColor: automation?.engine_running ? "var(--status-ok)" : "var(--text-muted)" }}
          />
          <span>Auto-monitor</span>
          <span className="tabular-nums font-mono font-medium text-[var(--text-primary)]">
            {automation?.active_schedules ?? 0}
          </span>
        </div>
      </div>

      {/* Signature Command Spotlight Bar */}
      <form onSubmit={handleLaunch} className="surface-card overflow-hidden">
        <div className="flex flex-wrap items-center gap-2.5 p-3">
          <div className="relative min-w-[240px] flex-1">
            <Search
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]"
              strokeWidth={1.75}
            />
            <input
              ref={inputRef}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={launching}
              placeholder="Enter any company name to research... e.g. Bank Mandiri"
              className="h-10 w-full rounded-lg bg-transparent pl-10 pr-3 text-[14px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
            />
          </div>

          {isDemo ? (
            <span className="inline-flex h-9 items-center rounded-lg bg-[var(--bg-subtle)] px-3 font-mono text-[11.5px] text-[var(--text-muted)]">
              Demo sandbox
            </span>
          ) : hasByokKey ? (
            <span className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[var(--status-ok-bg)] px-3 font-mono text-[11.5px] font-medium text-[var(--status-ok)]">
              <span className="h-1.5 w-1.5 rounded-full bg-[var(--status-ok)]" />
              Live AI · {activeModelLabel || "BYOK"}
            </span>
          ) : (
            <button
              type="button"
              onClick={onOpenVault}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[var(--status-warn-bg)] px-3 text-[12px] font-medium text-[var(--status-warn)] hover:opacity-90"
            >
              Add API Key
            </button>
          )}

          <button
            type="button"
            onClick={() => setShowOptions((v) => !v)}
            className={`inline-flex h-10 items-center gap-1.5 rounded-lg border px-3 text-[13px] font-medium transition-colors ${
              showOptions || files.length > 0
                ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-strong)]"
                : "border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:border-[var(--border-strong)]"
            }`}
          >
            <Paperclip className="h-3.5 w-3.5" strokeWidth={1.75} />
            Attach
            {files.length > 0 && <span className="tabular-nums font-mono text-[11px]">({files.length})</span>}
          </button>

          <button
            type="submit"
            disabled={launching}
            className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#10B981] px-5 text-[13.5px] font-medium text-white shadow-xs transition-colors hover:bg-[#059669] disabled:opacity-60"
          >
            {launching ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Analyzing
              </>
            ) : (
              <>
                Analyze
                <ArrowRight className="h-4 w-4" strokeWidth={1.75} />
              </>
            )}
          </button>
        </div>

        {/* Collapsible Attachment & Settings Drawer */}
        {showOptions && !launching && (
          <div className="grid grid-cols-1 gap-3 border-t border-[var(--border-hairline)] bg-[var(--bg-app)] p-3.5 md:grid-cols-12">
            <div className="md:col-span-4">
              <input
                value={websiteUrl}
                onChange={(e) => setWebsiteUrl(e.target.value)}
                placeholder="Website URL (optional)"
                className="h-9 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[13px]"
              />
            </div>
            <div className="md:col-span-5">
              <input
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Quick note (e.g. CFO prefers OpEx, MPLS renewal Q4)"
                className="h-9 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[13px]"
              />
            </div>
            <div className="grid grid-cols-3 gap-2 md:col-span-3">
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value as OutputLanguage)}
                className="h-9 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 text-[12.5px]"
              >
                <option value="id">ID</option>
                <option value="en">EN</option>
              </select>
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
                className="h-9 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 text-[12.5px]"
              >
                <option value="IDR">IDR</option>
                <option value="USD">USD</option>
              </select>
              <select
                value={watchHours}
                onChange={(e) => setWatchHours(Number(e.target.value))}
                className="h-9 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 text-[12.5px]"
              >
                <option value={24}>24h</option>
                <option value={6}>6h</option>
                <option value={168}>7d</option>
                <option value={0}>Off</option>
              </select>
            </div>
            <div className="flex flex-wrap items-center gap-2 md:col-span-12">
              <input
                ref={fileRef}
                type="file"
                multiple
                accept=".pdf,.docx,.xlsx,.csv,.txt"
                onChange={(e) => setFiles(Array.from(e.target.files || []))}
                className="hidden"
              />
              <button
                type="button"
                onClick={() => fileRef.current?.click()}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[12.5px] text-[var(--text-secondary)] hover:border-[var(--border-strong)]"
              >
                <FileText className="h-3.5 w-3.5" strokeWidth={1.6} />
                Upload PDF / DOCX / XLSX
              </button>
              {files.map((f, idx) => (
                <span
                  key={`${f.name}-${idx}`}
                  className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 py-0.5 text-[12px]"
                >
                  {f.name}
                  <button
                    type="button"
                    onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                    className="text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Authentic Real-Time SSE Progress Feed OR Quick Try Chips */}
        {launching ? (
          <div className="space-y-3 border-t border-[var(--border-hairline)] bg-[var(--bg-app)] px-4 py-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-4">
                {STREAM_STEPS.map((st) => {
                  const state = stepStates[st.id];
                  const done = state === "done";
                  const active = state === "running";
                  return (
                    <div
                      key={st.id}
                      className={`flex items-center gap-1.5 text-[12px] ${
                        done
                          ? "font-medium text-[var(--status-ok)]"
                          : active
                            ? "font-semibold text-[var(--text-primary)]"
                            : "text-[var(--text-muted)]"
                      }`}
                    >
                      {done ? (
                        <Check className="h-3.5 w-3.5" strokeWidth={2.2} />
                      ) : active ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-[#10B981]" />
                      ) : (
                        <span className="h-1.5 w-1.5 rounded-full bg-[var(--border-strong)]" />
                      )}
                      <span>{st.label}</span>
                    </div>
                  );
                })}
              </div>
              <span className="tabular-nums rounded-full bg-[var(--bg-surface)] px-2.5 py-0.5 font-mono text-[11px] text-[var(--text-secondary)]">
                {liveElapsed.toFixed(1)}s live
              </span>
            </div>
            <div className="space-y-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-2 font-mono text-[11.5px]">
              {liveLogs.slice(-4).map((l, i) => (
                <div key={i} className="flex items-start justify-between gap-3">
                  <span className="text-[var(--text-secondary)]">
                    <span className="text-[var(--accent-strong)]">›</span> {l.msg}
                    {l.detail ? <span className="text-[var(--text-muted)]"> — {l.detail}</span> : null}
                  </span>
                  {l.sec !== undefined && (
                    <span className="shrink-0 tabular-nums text-[var(--text-muted)]">{l.sec.toFixed(1)}s</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap items-center gap-2 border-t border-[var(--border-hairline)] bg-[var(--bg-app)]/60 px-3.5 py-2 text-[12px]">
            <span className="text-[var(--text-muted)]">Try</span>
            {presets.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => setPrompt(p.value)}
                className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 py-0.5 text-[12px] font-medium text-[var(--text-secondary)] transition-colors hover:border-[var(--accent)] hover:text-[var(--accent-strong)]"
              >
                {p.label}
              </button>
            ))}
          </div>
        )}
        {launchError && !launching && (
          <div className="flex items-start justify-between gap-3 border-t border-rose-300/60 bg-rose-50 px-4 py-2.5 text-[12.5px] text-rose-900 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-200">
            <div>
              <strong>Analisis gagal:</strong> {launchError}
            </div>
            <button
              type="button"
              onClick={() => setLaunchError(null)}
              className="shrink-0 rounded p-0.5 opacity-70 hover:opacity-100"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </form>

      {/* Visual Analytics Trio (Stripe / Pepper / Fitshop Inspired — 100% Real Live Data) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Card 1: Pipeline Value + Real Bar Chart */}
        <div className="surface-card flex flex-col justify-between p-5 lg:col-span-5">
          <div className="flex items-start justify-between">
            <div>
              <div className="text-[13px] font-medium text-[var(--text-muted)]">Pipeline value</div>
              <div className="mt-1 tabular-nums text-[28px] font-semibold leading-tight tracking-[-0.03em] text-[var(--text-primary)]">
                {formatMoney(metrics.total_opportunity_idr, "IDR")}
              </div>
            </div>
            <span className="rounded-full bg-[var(--accent-soft)] px-2.5 py-0.5 text-[12px] font-medium text-[var(--accent-strong)]">
              3-year
            </span>
          </div>

          <div className="mt-4 h-[108px] w-full">
            {pipelineChartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={pipelineChartData} margin={{ top: 6, right: 4, left: 4, bottom: 0 }}>
                  <XAxis
                    dataKey="name"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: "var(--text-muted)", fontSize: 11 }}
                  />
                  <Tooltip
                    cursor={{ fill: "var(--bg-subtle)" }}
                    formatter={(val) => [`Rp ${val} M`, "3-yr value"]}
                    contentStyle={{
                      backgroundColor: "var(--bg-surface)",
                      border: "1px solid var(--border-hairline)",
                      borderRadius: "10px",
                      fontSize: "12px",
                      color: "var(--text-primary)",
                      boxShadow: "0 8px 20px rgba(0,0,0,0.08)",
                    }}
                  />
                  <Bar
                    dataKey="value"
                    radius={[6, 6, 0, 0]}
                    maxBarSize={44}
                    onClick={(d) => {
                      const payload = d as unknown as { accountId?: string };
                      if (payload?.accountId) onSelectAccount(payload.accountId);
                    }}
                    className="cursor-pointer"
                  >
                    {pipelineChartData.map((_, idx) => (
                      <Cell
                        key={idx}
                        fill={idx === 0 ? "#10B981" : idx === 1 ? "#2563EB" : "#4F46E5"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center rounded-lg bg-[var(--bg-app)] text-[12.5px] text-[var(--text-muted)]">
                Analyze an account to visualize deal sizing
              </div>
            )}
          </div>
        </div>

        {/* Card 2: Deal Readiness Radial Gauge */}
        <div className="surface-card flex flex-col justify-between p-5 lg:col-span-4">
          <div className="flex items-center justify-between">
            <span className="text-[13px] font-medium text-[var(--text-muted)]">Deal readiness</span>
            <span className="text-[12px] text-[var(--text-muted)]">Average</span>
          </div>

          <div className="mt-3 flex items-center gap-6">
            <div className="relative flex h-[104px] w-[104px] shrink-0 items-center justify-center">
              <svg width="104" height="104" viewBox="0 0 104 104" className="-rotate-90">
                <circle
                  cx="52"
                  cy="52"
                  r={ringR}
                  fill="none"
                  stroke="var(--bg-subtle)"
                  strokeWidth="9"
                />
                {metrics.avg_readiness_score !== null && (
                  <circle
                    cx="52"
                    cy="52"
                    r={ringR}
                    fill="none"
                    stroke={scoreColor(metrics.avg_readiness_score)}
                    strokeWidth="9"
                    strokeLinecap="round"
                    strokeDasharray={ringC}
                    strokeDashoffset={ringDash}
                    style={{ transition: "stroke-dashoffset 0.5s ease" }}
                  />
                )}
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className="tabular-nums text-[22px] font-semibold leading-none text-[var(--text-primary)]">
                  {metrics.avg_readiness_score !== null ? Math.round(metrics.avg_readiness_score) : "—"}
                </span>
                <span className="mt-0.5 text-[11px] text-[var(--text-muted)]">/ 100</span>
              </div>
            </div>

            <div className="flex-1 space-y-2.5 text-[13px]">
              <div className="flex items-center justify-between">
                <span className="text-[var(--text-secondary)]">Sources</span>
                <span className="tabular-nums font-semibold text-[var(--text-primary)]">{metrics.total_signals}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[var(--text-secondary)]">New alerts</span>
                <span className="tabular-nums font-semibold text-[var(--accent-strong)]">
                  {metrics.total_deltas > 0 ? `+${metrics.total_deltas}` : "0"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[var(--text-secondary)]">Auto runs</span>
                <span className="tabular-nums font-semibold text-[var(--text-primary)]">
                  {automation?.total_autonomous_runs ?? 0}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Card 3: Stage Breakdown Donut (Pepper Deals style) */}
        <div className="surface-card flex flex-col justify-between p-5 lg:col-span-3">
          <div className="text-[13px] font-medium text-[var(--text-muted)]">Stages</div>

          <div className="mt-3 flex items-center gap-4">
            <div className="relative flex h-[88px] w-[88px] shrink-0 items-center justify-center">
              <svg width="88" height="88" viewBox="0 0 88 88" className="-rotate-90">
                <circle cx="44" cy="44" r={donutR} fill="none" stroke="var(--bg-subtle)" strokeWidth="9" />
                {stageStats.count > 0 && (
                  <>
                    <circle
                      cx="44"
                      cy="44"
                      r={donutR}
                      fill="none"
                      stroke="#10B981"
                      strokeWidth="9"
                      strokeDasharray={`${segApproved} ${donutC}`}
                      strokeDashoffset={0}
                    />
                    <circle
                      cx="44"
                      cy="44"
                      r={donutR}
                      fill="none"
                      stroke="#F59E0B"
                      strokeWidth="9"
                      strokeDasharray={`${segPending} ${donutC}`}
                      strokeDashoffset={-segApproved}
                    />
                    <circle
                      cx="44"
                      cy="44"
                      r={donutR}
                      fill="none"
                      stroke="#2563EB"
                      strokeWidth="9"
                      strokeDasharray={`${segDraft} ${donutC}`}
                      strokeDashoffset={-(segApproved + segPending)}
                    />
                  </>
                )}
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className="tabular-nums text-[18px] font-semibold leading-none text-[var(--text-primary)]">
                  {stageStats.count}
                </span>
                <span className="text-[10.5px] text-[var(--text-muted)]">Total</span>
              </div>
            </div>

            <div className="flex-1 space-y-2 text-[12.5px]">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[var(--text-secondary)]">
                  <span className="h-2 w-2 rounded-full bg-[#10B981]" />
                  Approved
                </span>
                <span className="tabular-nums font-semibold text-[var(--text-primary)]">{stageStats.approved}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[var(--text-secondary)]">
                  <span className="h-2 w-2 rounded-full bg-[#F59E0B]" />
                  Pending
                </span>
                <span className="tabular-nums font-semibold text-[var(--text-primary)]">{stageStats.pending}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[var(--text-secondary)]">
                  <span className="h-2 w-2 rounded-full bg-[#2563EB]" />
                  Draft
                </span>
                <span className="tabular-nums font-semibold text-[var(--text-primary)]">{stageStats.draft}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Accounts Table Card */}
      <div className="surface-card overflow-hidden">
        {/* Table Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-3.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]"
                strokeWidth={1.75}
              />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter accounts..."
                className="h-8 w-52 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] pl-8 pr-3 text-[13px] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)]"
              />
            </div>

            <div className="flex items-center rounded-lg bg-[var(--bg-subtle)] p-0.5 text-[12.5px]">
              {(
                [
                  { id: "all", label: "All" },
                  { id: "waiting", label: "Pending" },
                  { id: "approved", label: "Approved" },
                ] as const
              ).map((f) => (
                <button
                  key={f.id}
                  onClick={() => setStatusFilter(f.id)}
                  className={`rounded-md px-3 py-1 font-medium transition-all ${
                    statusFilter === f.id
                      ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                      : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center rounded-lg bg-[var(--bg-subtle)] p-0.5">
            <button
              onClick={() => setViewMode("table")}
              title="Table"
              className={`rounded-md p-1.5 transition-all ${
                viewMode === "table"
                  ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-muted)]"
              }`}
            >
              <List className="h-3.5 w-3.5" strokeWidth={1.75} />
            </button>
            <button
              onClick={() => setViewMode("grid")}
              title="Cards"
              className={`rounded-md p-1.5 transition-all ${
                viewMode === "grid"
                  ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-muted)]"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" strokeWidth={1.75} />
            </button>
          </div>
        </div>

        {/* Body */}
        {loading ? (
          <div className="flex items-center justify-center py-14 text-[13px] text-[var(--text-muted)]">
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            Loading accounts...
          </div>
        ) : filtered.length === 0 ? (
          <div className="px-6 py-14 text-center">
            <div className="text-[14px] font-medium text-[var(--text-primary)]">No accounts yet</div>
            <p className="mt-1 text-[13px] text-[var(--text-muted)]">
              Type any company name above and click Analyze.
            </p>
          </div>
        ) : viewMode === "table" ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left">
              <thead>
                <tr className="border-b border-[var(--border-hairline)] bg-[var(--bg-app)]/70 text-[12px] font-medium text-[var(--text-muted)]">
                  <th className="py-3 pl-5 pr-4 font-medium">Company</th>
                  <th className="px-4 py-3 font-medium">KYC Risk</th>
                  <th className="px-4 py-3 text-right font-medium">Deal Value</th>
                  <th className="px-6 py-3 font-medium">Readiness</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="py-3 pl-4 pr-5 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-hairline)] text-[13.5px]">
                {filtered.map((acc) => {
                  const tone = monogramTone(acc.industry);
                  const st = statusPill(acc.latest_run_status);
                  const rk = riskPill(acc.latest_kyc_risk);
                  const sc = acc.latest_readiness_score;
                  return (
                    <tr
                      key={acc.account_id}
                      onClick={() => onSelectAccount(acc.account_id)}
                      className="group cursor-pointer transition-colors hover:bg-[var(--bg-app)]/80"
                    >
                      <td className="py-3.5 pl-5 pr-4">
                        <div className="flex items-center gap-3">
                          <div
                            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg font-mono text-[12px] font-semibold"
                            style={{ backgroundColor: tone.bg, color: tone.fg }}
                          >
                            {companyMonogram(acc.company_name)}
                          </div>
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="truncate font-semibold text-[var(--text-primary)]">
                                {acc.company_name}
                              </span>
                              {acc.delta_signal_count > 0 && (
                                <span className="rounded-full bg-[var(--accent-soft)] px-2 py-0.5 font-mono text-[11px] font-medium text-[var(--accent-strong)]">
                                  +{acc.delta_signal_count}
                                </span>
                              )}
                            </div>
                            <div className="text-[12px] text-[var(--text-muted)]">{shortSector(acc.industry)}</div>
                          </div>
                        </div>
                      </td>

                      <td className="whitespace-nowrap px-4 py-3.5">
                        <span
                          className="inline-flex rounded-full px-2.5 py-0.5 text-[12px] font-medium"
                          style={{ backgroundColor: rk.bg, color: rk.fg }}
                        >
                          {rk.label}
                        </span>
                      </td>

                      <td className="whitespace-nowrap px-4 py-3.5 text-right tabular-nums font-semibold text-[var(--text-primary)]">
                        {acc.latest_opportunity_idr > 0 ? formatMoney(acc.latest_opportunity_idr, acc.currency) : "—"}
                      </td>

                      <td className="whitespace-nowrap px-6 py-3.5">
                        {sc !== null ? (
                          <div className="flex items-center gap-2.5">
                            <div className="h-2 w-20 overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                              <div
                                className="h-full rounded-full"
                                style={{ width: `${sc}%`, backgroundColor: scoreColor(sc) }}
                              />
                            </div>
                            <span className="tabular-nums font-mono text-[12.5px] font-medium text-[var(--text-primary)]">
                              {sc}
                            </span>
                          </div>
                        ) : (
                          <span className="text-[var(--text-muted)]">—</span>
                        )}
                      </td>

                      <td className="whitespace-nowrap px-4 py-3.5">
                        <span
                          className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[12px] font-medium"
                          style={{ backgroundColor: st.bg, color: st.fg }}
                        >
                          <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: st.fg }} />
                          {st.label}
                        </span>
                      </td>

                      <td
                        className="whitespace-nowrap py-3.5 pl-4 pr-5 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center gap-1">
                          <button
                            onClick={() => onSelectAccount(acc.account_id)}
                            className="inline-flex h-8 items-center gap-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent)] hover:text-[var(--accent-strong)]"
                          >
                            Open
                            <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.75} />
                          </button>
                          <button
                            onClick={async () => {
                              setScanningId(acc.account_id);
                              try {
                                await onTriggerAutomation(acc.account_id);
                              } finally {
                                setScanningId(null);
                              }
                            }}
                            disabled={scanningId === acc.account_id}
                            title="Scan news now"
                            className="flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                          >
                            {scanningId === acc.account_id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Radar className="h-3.5 w-3.5" strokeWidth={1.6} />
                            )}
                          </button>
                          <button
                            onClick={() => onDeleteAccount(acc.account_id)}
                            title="Delete"
                            className="flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-muted)] hover:bg-[var(--status-danger-bg)] hover:text-[var(--status-danger)]"
                          >
                            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.6} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 p-5 md:grid-cols-2 lg:grid-cols-3">
            {filtered.map((acc) => {
              const tone = monogramTone(acc.industry);
              const st = statusPill(acc.latest_run_status);
              const sc = acc.latest_readiness_score;
              return (
                <div
                  key={acc.account_id}
                  onClick={() => onSelectAccount(acc.account_id)}
                  className="cursor-pointer rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-4 transition-all hover:border-[var(--accent)]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-3">
                      <div
                        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg font-mono text-[12px] font-semibold"
                        style={{ backgroundColor: tone.bg, color: tone.fg }}
                      >
                        {companyMonogram(acc.company_name)}
                      </div>
                      <div className="min-w-0">
                        <div className="truncate font-semibold text-[var(--text-primary)]">{acc.company_name}</div>
                        <div className="text-[12px] text-[var(--text-muted)]">{shortSector(acc.industry)}</div>
                      </div>
                    </div>
                    <span
                      className="rounded-full px-2.5 py-0.5 text-[11.5px] font-medium"
                      style={{ backgroundColor: st.bg, color: st.fg }}
                    >
                      {st.label}
                    </span>
                  </div>

                  <div className="mt-4 flex items-end justify-between border-t border-[var(--border-hairline)] pt-3">
                    <div>
                      <div className="text-[11.5px] text-[var(--text-muted)]">Deal value</div>
                      <div className="tabular-nums text-[17px] font-semibold text-[var(--text-primary)]">
                        {acc.latest_opportunity_idr > 0 ? formatMoney(acc.latest_opportunity_idr, acc.currency) : "—"}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-[11.5px] text-[var(--text-muted)]">Readiness</div>
                      <div className="tabular-nums text-[15px] font-semibold" style={{ color: scoreColor(sc) }}>
                        {sc !== null ? `${sc}/100` : "—"}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
