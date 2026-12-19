"use client";

import React, { useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search,
  LayoutGrid,
  List,
  Radar,
  ArrowUpRight,
  Trash2,
  Building2,
  Sparkles,
  CheckCircle2,
  Clock,
  AlertCircle,
  Loader2,
  Paperclip,
  SlidersHorizontal,
  Zap,
  FileText,
  Presentation,
} from "lucide-react";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import type {
  AccountRecord,
  AutomationStatus,
  CurrencyCode,
  ExecutionMode,
  OutputLanguage,
  PortfolioMetrics,
} from "@/lib/types";
import { formatMoney } from "@/lib/api";

interface AccountsHubViewProps {
  accounts: AccountRecord[];
  metrics: PortfolioMetrics;
  automation: AutomationStatus | null;
  loading: boolean;
  isDemo: boolean;
  hasByokKey: boolean;
  onSelectAccount: (accountId: string) => void;
  onAutopilotLaunch: (payload: {
    target_prompt: string;
    notes: string;
    website_url: string;
    execution_mode: ExecutionMode;
    output_language: OutputLanguage;
    currency: CurrencyCode;
    watch_interval_hours: number;
    files: File[];
  }) => Promise<void>;
  onDeleteAccount: (accountId: string) => Promise<void>;
  onTriggerAutomation: (accountId: string) => Promise<void>;
}

const EXAMPLE_PROMPTS = [
  "PT Bank Mandiri — Sovereign Cloud & SD-WAN",
  "April Asia — Private LTE Area Pabrik",
  "RS Siloam Hospitals — Healthcare Cloud & Anti-Ransomware",
  "PT Pelindo — Private 5G Terminal & Fleet IoT",
];

function StatusBadge({ status }: { status: AccountRecord["latest_run_status"] }) {
  if (status === "COMPLETED") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-500">
        <CheckCircle2 className="h-3 w-3" /> Approved
      </span>
    );
  }
  if (status === "WAITING_APPROVAL") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-medium text-amber-500">
        <Clock className="h-3 w-3" /> Review Ready
      </span>
    );
  }
  if (status === "REJECTED") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/15 px-2.5 py-0.5 text-[11px] font-medium text-rose-500">
        <AlertCircle className="h-3 w-3" /> Rejected
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 text-[11px] font-medium text-[var(--text-muted)]">
      Draft
    </span>
  );
}

export default function AccountsHubView({
  accounts,
  metrics,
  automation,
  loading,
  isDemo,
  hasByokKey,
  onSelectAccount,
  onAutopilotLaunch,
  onDeleteAccount,
  onTriggerAutomation,
}: AccountsHubViewProps) {
  // 1-Box Zero-Friction Auto-Pilot State
  const [targetPrompt, setTargetPrompt] = useState("");
  const [showOptions, setShowOptions] = useState(false);
  const [notes, setNotes] = useState("");
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [execMode, setExecMode] = useState<ExecutionMode>(hasByokKey ? "live_byok" : "free_python");
  const [outputLang, setOutputLang] = useState<OutputLanguage>("id");
  const [currency, setCurrency] = useState<CurrencyCode>("IDR");
  const [watchInterval, setWatchInterval] = useState<number>(24);
  const [attachedFiles, setAttachedFiles] = useState<File[]>([]);
  const [launching, setLaunching] = useState(false);

  // Portfolio Filter State
  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState<string>("ALL");
  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");
  const [scanningId, setScanningId] = useState<string | null>(null);

  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetPrompt.trim()) return;
    setLaunching(true);
    try {
      await onAutopilotLaunch({
        target_prompt: targetPrompt.trim(),
        notes: notes.trim(),
        website_url: websiteUrl.trim(),
        execution_mode: execMode,
        output_language: outputLang,
        currency,
        watch_interval_hours: watchInterval,
        files: attachedFiles,
      });
      setTargetPrompt("");
      setNotes("");
      setWebsiteUrl("");
      setAttachedFiles([]);
      setShowOptions(false);
    } finally {
      setLaunching(false);
    }
  };

  const filtered = useMemo(() => {
    return accounts.filter((a) => {
      const q = search.trim().toLowerCase();
      const matchQ =
        !q ||
        a.company_name.toLowerCase().includes(q) ||
        a.industry.toLowerCase().includes(q) ||
        a.objective.toLowerCase().includes(q);
      const matchStage = stageFilter === "ALL" || a.latest_run_status === stageFilter;
      return matchQ && matchStage;
    });
  }, [accounts, search, stageFilter]);

  const stageChartData = useMemo(() => {
    const completed = accounts.filter((a) => a.latest_run_status === "COMPLETED").length;
    const waiting = accounts.filter((a) => a.latest_run_status === "WAITING_APPROVAL").length;
    const idle = accounts.length - completed - waiting;
    if (accounts.length === 0) return [{ name: "Empty", value: 1, color: "#334155" }];
    return [
      { name: "Approved", value: completed, color: "#10B981" },
      { name: "Review Ready", value: waiting, color: "#F59E0B" },
      { name: "Draft", value: idle, color: "#64748B" },
    ].filter((d) => d.value > 0);
  }, [accounts]);

  const signalChartData = useMemo(() => {
    const base = Math.max(0, metrics.total_signals - metrics.total_deltas);
    const delta = metrics.total_deltas;
    if (metrics.total_signals === 0) return [{ name: "None", value: 1, color: "#334155" }];
    return [
      { name: "Verified", value: base, color: "#3B82F6" },
      { name: "Delta Alert", value: delta, color: "#10B981" },
    ].filter((d) => d.value > 0);
  }, [metrics]);

  const sparkBars = useMemo(() => {
    if (accounts.length === 0) return [0, 0, 0, 0, 0, 0];
    const vals = accounts.map((a) => a.latest_opportunity_idr || 0);
    const maxV = Math.max(...vals, 1);
    return vals.slice(0, 8).map((v) => (v > 0 ? Math.max(16, Math.round((v / maxV) * 100)) : 12));
  }, [accounts]);

  return (
    <div className="space-y-6">
      {/* =================================================================== */}
      {/* ZERO-FRICTION 1-BOX AUTO-PILOT COMMAND LAUNCHPAD                    */}
      {/* =================================================================== */}
      <div className="rounded-2xl border border-emerald-500/30 bg-[var(--bg-surface)] p-5 sm:p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-500">
                <Zap className="h-3 w-3" /> Proactive Account Hunting Auto-Pilot
              </span>
              {automation?.engine_running && (
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 text-[11px] text-[var(--text-secondary)]">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  Scheduler Active ({automation.active_schedules} watched)
                </span>
              )}
              {isDemo && (
                <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-medium text-amber-500">
                  Public Demo Sandbox
                </span>
              )}
            </div>
            <h1 className="mt-2 text-xl sm:text-2xl font-bold tracking-tight">
              Ketik nama perusahaan target — AI langsung riset &amp; buatkan Account Plan + Pitching Deck
            </h1>
            <p className="mt-1 text-xs sm:text-sm text-[var(--text-muted)]">
              Tanpa form panjang. AI otomatis mendeteksi industri &amp; incumbent, menarik berita/OSINT, menyusun{" "}
              <strong className="text-[var(--text-secondary)]">Strategic Account Plan PDF (5 Hal.)</strong>,{" "}
              <strong className="text-[var(--text-secondary)]">Consulting Pitch Deck (.pptx)</strong>,{" "}
              <strong className="text-[var(--text-secondary)]">Calendar Invite (.ics)</strong>, &amp; mengaktifkan Auto-Watchlist.
            </p>
          </div>
        </div>

        <form onSubmit={handleLaunch} className="mt-4 space-y-3">
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Sparkles className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-emerald-500" />
              <input
                required
                value={targetPrompt}
                onChange={(e) => setTargetPrompt(e.target.value)}
                disabled={launching}
                placeholder='Contoh: "PT Bank Mandiri" atau "April Asia — Private LTE" atau "RS Siloam"'
                className="w-full rounded-xl border border-[var(--border-strong)] bg-[var(--bg-app)] py-3 pl-10 pr-4 text-sm focus:border-emerald-500 focus:outline-none"
              />
            </div>

            <button
              type="button"
              onClick={() => setShowOptions((v) => !v)}
              className={`inline-flex items-center justify-center gap-1.5 rounded-xl border px-3.5 py-3 text-xs font-medium transition ${
                showOptions || attachedFiles.length > 0
                  ? "border-emerald-500/50 bg-emerald-500/10 text-emerald-500"
                  : "border-[var(--border-subtle)] bg-[var(--bg-app)] text-[var(--text-secondary)] hover:border-emerald-500"
              }`}
            >
              <SlidersHorizontal className="h-4 w-4" />
              {attachedFiles.length > 0 ? `${attachedFiles.length} File` : "Options / PDF"}
            </button>

            <button
              type="submit"
              disabled={launching || !targetPrompt.trim()}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-600 disabled:opacity-60"
            >
              {launching ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> AI Researching &amp; Building...
                </>
              ) : (
                <>
                  <Zap className="h-4 w-4" /> Launch Auto-Pilot
                </>
              )}
            </button>
          </div>

          {/* Quick clickable example chips */}
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span className="text-[var(--text-muted)]">Coba cepat:</span>
            {EXAMPLE_PROMPTS.map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => setTargetPrompt(ex)}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-1 text-[var(--text-secondary)] transition hover:border-emerald-500 hover:text-emerald-500"
              >
                {ex}
              </button>
            ))}
          </div>

          {/* Optional Progressive Disclosure Drawer (PDF Upload + Notes + Engine + Watch Schedule) */}
          <AnimatePresence>
            {showOptions && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                className="overflow-hidden"
              >
                <div className="mt-2 grid grid-cols-1 gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4 sm:grid-cols-2 lg:grid-cols-4 text-xs">
                  <div>
                    <label className="mb-1 block font-medium text-[var(--text-secondary)]">AI Engine</label>
                    <select
                      value={execMode}
                      onChange={(e) => setExecMode(e.target.value as ExecutionMode)}
                      className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-2"
                    >
                      <option value="free_python">Free Python Engine (Rp 0)</option>
                      <option value="live_byok">Live BYOK AI (Full LLM Synthesis)</option>
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block font-medium text-[var(--text-secondary)]">Auto-Monitor Watchlist</label>
                    <select
                      value={watchInterval}
                      onChange={(e) => setWatchInterval(Number(e.target.value))}
                      className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-2"
                    >
                      <option value={24}>Auto-Scan Daily (24h)</option>
                      <option value={6}>Auto-Scan Every 6 Hours</option>
                      <option value={168}>Auto-Scan Weekly</option>
                      <option value={0}>Manual Only</option>
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block font-medium text-[var(--text-secondary)]">Language &amp; Currency</label>
                    <div className="grid grid-cols-2 gap-1.5">
                      <select
                        value={outputLang}
                        onChange={(e) => setOutputLang(e.target.value as OutputLanguage)}
                        className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-2"
                      >
                        <option value="id">ID</option>
                        <option value="en">EN</option>
                      </select>
                      <select
                        value={currency}
                        onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
                        className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-2"
                      >
                        <option value="IDR">IDR</option>
                        <option value="USD">USD</option>
                      </select>
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block font-medium text-[var(--text-secondary)]">Attach Annual Report / Brief</label>
                    <label className="flex cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-2 text-[var(--text-secondary)] hover:border-emerald-500 hover:text-emerald-500">
                      <Paperclip className="h-3.5 w-3.5" />
                      {attachedFiles.length > 0 ? `${attachedFiles.length} file(s) ready` : "PDF / DOCX / XLSX"}
                      <input
                        type="file"
                        multiple
                        accept=".pdf,.docx,.xlsx,.csv,.txt,.md"
                        onChange={(e) => setAttachedFiles(Array.from(e.target.files || []))}
                        className="hidden"
                      />
                    </label>
                  </div>

                  <div className="sm:col-span-2">
                    <label className="mb-1 block font-medium text-[var(--text-secondary)]">Website URL (Optional)</label>
                    <input
                      value={websiteUrl}
                      onChange={(e) => setWebsiteUrl(e.target.value)}
                      placeholder="https://company.co.id (AI will scrape live context)"
                      className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2"
                    />
                  </div>

                  <div className="sm:col-span-2">
                    <label className="mb-1 block font-medium text-[var(--text-secondary)]">Insider Field Intel / Notes (Optional)</label>
                    <input
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="Contoh: CFO minta full OpEx, kontrak incumbent habis Q4, 80 cabang..."
                      className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2"
                    />
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </form>
      </div>

      {/* 4 Live Portfolio Bento KPI Cards (Zero Placeholders!) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="flex items-center justify-between text-xs font-medium text-[var(--text-muted)]">
            <span>Proactive Pipeline (3-Yr)</span>
            <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-500">
              {metrics.total_accounts} accounts
            </span>
          </div>
          <div className="mt-2 text-2xl font-bold tracking-tight">
            {formatMoney(metrics.total_opportunity_idr, "IDR")}
          </div>
          <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
            {metrics.total_opportunity_idr > 0
              ? "Proportional 3-Yr opportunity across accounts"
              : "Launch Auto-Pilot above to size your first account"}
          </p>
          <div className="mt-4 flex h-10 items-end gap-1.5">
            {sparkBars.map((h, i) => (
              <div
                key={i}
                style={{ height: `${h}%` }}
                className={`flex-1 rounded-t-md transition-all ${
                  metrics.total_opportunity_idr > 0 ? "bg-emerald-500/80" : "bg-[var(--bg-subtle)]"
                }`}
              />
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="flex items-center justify-between text-xs font-medium text-[var(--text-muted)]">
            <span>Avg Account Readiness</span>
            <span className="rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)]">
              MEDDPICC + Red-Team
            </span>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold tracking-tight">
              {metrics.avg_readiness_score !== null ? `${metrics.avg_readiness_score}/100` : "—"}
            </span>
            {metrics.avg_readiness_score !== null && (
              <span className="text-xs font-medium text-emerald-500">
                {metrics.avg_readiness_score >= 80 ? "Executive Ready" : "In Discovery"}
              </span>
            )}
          </div>
          <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
            {metrics.avg_readiness_score !== null
              ? "Hardened by autonomous Red-Team critique"
              : "No account evaluations yet"}
          </p>
          <div className="mt-5 h-2.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
            <div
              className="h-full rounded-full bg-emerald-500 transition-all duration-500"
              style={{ width: `${metrics.avg_readiness_score ?? 0}%` }}
            />
          </div>
        </div>

        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="text-xs font-medium text-[var(--text-muted)]">Account Plan Stages</div>
          <div className="mt-2 flex items-center gap-4">
            <div className="relative h-20 w-20 shrink-0">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={stageChartData}
                    dataKey="value"
                    innerRadius={26}
                    outerRadius={38}
                    paddingAngle={accounts.length > 0 ? 3 : 0}
                    stroke="none"
                  >
                    {stageChartData.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      background: "var(--bg-surface)",
                      border: "1px solid var(--border-subtle)",
                      borderRadius: "10px",
                      fontSize: "12px",
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span className="text-sm font-bold">{accounts.length}</span>
                <span className="text-[9px] text-[var(--text-muted)]">Total</span>
              </div>
            </div>
            <div className="space-y-1.5 text-xs">
              {accounts.length === 0 ? (
                <span className="text-[var(--text-muted)]">0 accounts yet</span>
              ) : (
                stageChartData.map((s) => (
                  <div key={s.name} className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full" style={{ backgroundColor: s.color }} />
                    <span className="text-[var(--text-secondary)]">{s.name}</span>
                    <span className="font-semibold">{s.value}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="text-xs font-medium text-[var(--text-muted)]">Verified Signals &amp; Alerts</div>
          <div className="mt-2 flex items-center gap-4">
            <div className="relative h-20 w-20 shrink-0">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={signalChartData}
                    dataKey="value"
                    innerRadius={26}
                    outerRadius={38}
                    paddingAngle={metrics.total_signals > 0 ? 3 : 0}
                    stroke="none"
                  >
                    {signalChartData.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color} />
                    ))}
                  </Pie>
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span className="text-sm font-bold">{metrics.total_signals}</span>
                <span className="text-[9px] text-[var(--text-muted)]">Bukti</span>
              </div>
            </div>
            <div className="space-y-1.5 text-xs">
              {metrics.total_signals === 0 ? (
                <span className="text-[var(--text-muted)]">Auto-harvested via OSINT</span>
              ) : (
                <>
                  <div className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full bg-blue-500" />
                    <span className="text-[var(--text-secondary)]">Verified</span>
                    <span className="font-semibold">{metrics.total_signals}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full bg-emerald-500" />
                    <span className="text-[var(--text-secondary)]">Delta Alert</span>
                    <span className="font-semibold text-emerald-500">{metrics.total_deltas}</span>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Filter & View Bar */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[220px] max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search accounts..."
              className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] py-2 pl-9 pr-3 text-sm focus:border-emerald-500 focus:outline-none"
            />
          </div>
          <div className="flex items-center gap-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1 text-xs">
            {[
              { id: "ALL", label: "All" },
              { id: "WAITING_APPROVAL", label: "Review Ready" },
              { id: "COMPLETED", label: "Approved" },
              { id: "IDLE", label: "Draft" },
            ].map((f) => (
              <button
                key={f.id}
                onClick={() => setStageFilter(f.id)}
                className={`rounded-lg px-2.5 py-1.5 font-medium transition ${
                  stageFilter === f.id
                    ? "bg-emerald-500 text-white"
                    : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1">
          <button
            onClick={() => setViewMode("grid")}
            className={`rounded-lg p-1.5 ${viewMode === "grid" ? "bg-[var(--bg-subtle)] text-[var(--text-primary)]" : "text-[var(--text-muted)]"}`}
          >
            <LayoutGrid className="h-4 w-4" />
          </button>
          <button
            onClick={() => setViewMode("table")}
            className={`rounded-lg p-1.5 ${viewMode === "table" ? "bg-[var(--bg-subtle)] text-[var(--text-primary)]" : "text-[var(--text-muted)]"}`}
          >
            <List className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Account Cards */}
      {loading ? (
        <div className="flex items-center justify-center rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] py-16 text-sm text-[var(--text-muted)]">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-500" /> Loading target accounts...
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] px-6 py-14 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-500">
            <Building2 className="h-6 w-6" />
          </div>
          <h3 className="mt-4 text-base font-semibold">
            {accounts.length === 0 ? "Workspace kosong — ketik nama perusahaan di kotak Auto-Pilot di atas!" : "No matching accounts"}
          </h3>
          <p className="mt-1 max-w-md text-xs text-[var(--text-muted)]">
            Cukup 1 nama perusahaan → AI otomatis riset berita, petakan Buying Committee, susun Strategic Account Plan PDF 5 halaman &amp; 7-Slide Executive Pitch Deck.
          </p>
        </div>
      ) : viewMode === "grid" ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((acc) => (
            <motion.div
              key={acc.account_id}
              whileHover={{ y: -2 }}
              onClick={() => onSelectAccount(acc.account_id)}
              className="group cursor-pointer rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 transition hover:border-emerald-500/60"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="truncate text-base font-semibold group-hover:text-emerald-500 transition">
                      {acc.company_name}
                    </h3>
                    {acc.delta_signal_count > 0 && (
                      <span className="shrink-0 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                        +{acc.delta_signal_count} delta
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-[var(--text-muted)]">{acc.industry}</p>
                </div>
                <StatusBadge status={acc.latest_run_status} />
              </div>

              <p className="mt-3 line-clamp-2 text-xs text-[var(--text-secondary)]">{acc.objective}</p>

              <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl bg-[var(--bg-app)] p-3 text-xs">
                <div>
                  <div className="text-[10px] text-[var(--text-muted)]">Est. Value</div>
                  <div className="mt-0.5 font-semibold text-emerald-500">
                    {acc.latest_opportunity_idr > 0 ? formatMoney(acc.latest_opportunity_idr, acc.currency) : "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-[var(--text-muted)]">Readiness</div>
                  <div className="mt-0.5 font-semibold">
                    {acc.latest_readiness_score !== null ? `${acc.latest_readiness_score}/100` : "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-[var(--text-muted)]">Signals</div>
                  <div className="mt-0.5 font-semibold">{acc.signal_count} bukti</div>
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
                  <span className="inline-flex items-center gap-1"><FileText className="h-3 w-3" /> Plan PDF</span>
                  <span className="inline-flex items-center gap-1"><Presentation className="h-3 w-3" /> Deck</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={async (e) => {
                      e.stopPropagation();
                      setScanningId(acc.account_id);
                      try {
                        await onTriggerAutomation(acc.account_id);
                      } finally {
                        setScanningId(null);
                      }
                    }}
                    disabled={scanningId === acc.account_id}
                    title="Trigger Auto-Watchlist Scan & Alert"
                    className="rounded-lg border border-[var(--border-subtle)] p-1.5 text-[var(--text-muted)] transition hover:border-emerald-500 hover:text-emerald-500"
                  >
                    {scanningId === acc.account_id ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Radar className="h-3.5 w-3.5" />
                    )}
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteAccount(acc.account_id);
                    }}
                    title="Delete Account"
                    className="rounded-lg border border-[var(--border-subtle)] p-1.5 text-[var(--text-muted)] transition hover:border-rose-500 hover:text-rose-500"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                  <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/10 px-2.5 py-1 text-xs font-medium text-emerald-500">
                    Open <ArrowUpRight className="h-3.5 w-3.5" />
                  </span>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)]">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[var(--border-subtle)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
              <tr>
                <th className="px-5 py-3">Company</th>
                <th className="px-4 py-3">Industry</th>
                <th className="px-4 py-3">Signals</th>
                <th className="px-4 py-3">3-Yr Value</th>
                <th className="px-4 py-3">Readiness</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {filtered.map((acc) => (
                <tr
                  key={acc.account_id}
                  onClick={() => onSelectAccount(acc.account_id)}
                  className="cursor-pointer transition hover:bg-[var(--bg-subtle)]/50"
                >
                  <td className="px-5 py-3.5 font-medium">{acc.company_name}</td>
                  <td className="px-4 py-3.5 text-xs text-[var(--text-muted)]">{acc.industry}</td>
                  <td className="px-4 py-3.5 text-xs">{acc.signal_count}</td>
                  <td className="px-4 py-3.5 text-xs font-semibold text-emerald-500">
                    {acc.latest_opportunity_idr > 0 ? formatMoney(acc.latest_opportunity_idr, acc.currency) : "—"}
                  </td>
                  <td className="px-4 py-3.5 text-xs">
                    {acc.latest_readiness_score !== null ? `${acc.latest_readiness_score}/100` : "—"}
                  </td>
                  <td className="px-4 py-3.5">
                    <StatusBadge status={acc.latest_run_status} />
                  </td>
                  <td className="px-4 py-3.5 text-right">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteAccount(acc.account_id);
                      }}
                      className="rounded-lg p-1.5 text-[var(--text-muted)] hover:text-rose-500"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
