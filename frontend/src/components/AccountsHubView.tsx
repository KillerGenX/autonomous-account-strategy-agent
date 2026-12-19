"use client";

import React, { useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Plus,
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
  X,
  Loader2,
} from "lucide-react";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import type { AccountRecord, CurrencyCode, OutputLanguage, PortfolioMetrics } from "@/lib/types";
import { formatMoney } from "@/lib/api";

interface AccountsHubViewProps {
  accounts: AccountRecord[];
  metrics: PortfolioMetrics;
  loading: boolean;
  isDemo: boolean;
  onSelectAccount: (accountId: string) => void;
  onCreateAccount: (payload: {
    company_name: string;
    industry: string;
    website_url: string;
    objective: string;
    incumbent_competitor: string;
    output_language: OutputLanguage;
    currency: CurrencyCode;
    notes: string;
  }) => Promise<void>;
  onDeleteAccount: (accountId: string) => Promise<void>;
  onScanAccount: (accountId: string) => Promise<void>;
}

const INDUSTRIES = [
  "Banking & Financial Services",
  "Mining & Energy",
  "Manufacturing & Automotive",
  "Healthcare & Hospitals",
  "Logistics & Supply Chain",
  "Retail & FMCG",
  "Public Sector & BUMN",
  "Telecom & Digital Enterprise",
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
        <Clock className="h-3 w-3" /> Waiting HITL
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
      Ready to Run
    </span>
  );
}

export default function AccountsHubView({
  accounts,
  metrics,
  loading,
  isDemo,
  onSelectAccount,
  onCreateAccount,
  onDeleteAccount,
  onScanAccount,
}: AccountsHubViewProps) {
  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState<string>("ALL");
  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");
  const [modalOpen, setModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [scanningId, setScanningId] = useState<string | null>(null);

  // Create form state
  const [companyName, setCompanyName] = useState("");
  const [industry, setIndustry] = useState(INDUSTRIES[0]);
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [objective, setObjective] = useState("Modernisasi Sovereign Cloud, SD-WAN Multi-Site & Managed SOC");
  const [incumbent, setIncumbent] = useState("Global Hyperscaler & Legacy Telco");
  const [outputLang, setOutputLang] = useState<OutputLanguage>("id");
  const [currency, setCurrency] = useState<CurrencyCode>("IDR");
  const [notes, setNotes] = useState("");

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

  // Live computed chart data (ZERO placeholders!)
  const stageChartData = useMemo(() => {
    const completed = accounts.filter((a) => a.latest_run_status === "COMPLETED").length;
    const waiting = accounts.filter((a) => a.latest_run_status === "WAITING_APPROVAL").length;
    const idle = accounts.length - completed - waiting;
    if (accounts.length === 0) return [{ name: "Empty", value: 1, color: "#334155" }];
    return [
      { name: "Approved", value: completed, color: "#10B981" },
      { name: "Waiting HITL", value: waiting, color: "#F59E0B" },
      { name: "Idle", value: idle, color: "#64748B" },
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
    const vals = accounts.map((a) => a.latest_opportunity_idr || a.signal_count * 1_000_000_000);
    const maxV = Math.max(...vals, 1);
    return vals.slice(0, 8).map((v) => Math.max(14, Math.round((v / maxV) * 100)));
  }, [accounts]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!companyName.trim()) return;
    setSubmitting(true);
    try {
      await onCreateAccount({
        company_name: companyName.trim(),
        industry,
        website_url: websiteUrl.trim(),
        objective: objective.trim(),
        incumbent_competitor: incumbent.trim(),
        output_language: outputLang,
        currency,
        notes: notes.trim(),
      });
      setModalOpen(false);
      setCompanyName("");
      setWebsiteUrl("");
      setNotes("");
    } finally {
      setSubmitting(false);
    }
  };

  const handleQuickScan = async (e: React.MouseEvent, aid: string) => {
    e.stopPropagation();
    setScanningId(aid);
    try {
      await onScanAccount(aid);
    } finally {
      setScanningId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight">Target Accounts</h1>
            {isDemo && (
              <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-500">
                Public Demo Sandbox
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Autonomous multi-agent account research, MEDDPICC qualification, Red-Team battlecards &amp; executive pitch decks.
          </p>
        </div>
        <button
          onClick={() => setModalOpen(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-600"
        >
          <Plus className="h-4 w-4" />
          New Target Account
        </button>
      </div>

      {/* 4 Visual-First Live Bento Cards (Zero Hardcoded Placeholders!) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {/* Card 1: Opportunity Pipeline */}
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
              ? "Aggregated across latest LangGraph runs"
              : "Run LangGraph on an account to size pipeline"}
          </p>
          <div className="mt-4 flex h-10 items-end gap-1.5">
            {sparkBars.map((h, i) => (
              <div
                key={i}
                style={{ height: `${h > 0 ? h : 16}%` }}
                className={`flex-1 rounded-t-md transition-all ${
                  metrics.total_opportunity_idr > 0 ? "bg-emerald-500/80" : "bg-[var(--bg-subtle)]"
                }`}
              />
            ))}
          </div>
        </div>

        {/* Card 2: Avg MEDDPICC Readiness */}
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="flex items-center justify-between text-xs font-medium text-[var(--text-muted)]">
            <span>Avg Agent Readiness</span>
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
              ? "Hardened by self-critique revision loop"
              : "No agent evaluations completed yet"}
          </p>
          <div className="mt-5 h-2.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
            <div
              className="h-full rounded-full bg-emerald-500 transition-all duration-500"
              style={{ width: `${metrics.avg_readiness_score ?? 0}%` }}
            />
          </div>
        </div>

        {/* Card 3: Agent Workflow Stages Donut */}
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="text-xs font-medium text-[var(--text-muted)]">Agent Workflow Stages</div>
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
                <span className="text-[var(--text-muted)]">No target accounts yet</span>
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

        {/* Card 4: OSINT Signals & Watchlist Delta */}
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="text-xs font-medium text-[var(--text-muted)]">Intelligence Signals</div>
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
                <span className="text-[9px] text-[var(--text-muted)]">Signals</span>
              </div>
            </div>
            <div className="space-y-1.5 text-xs">
              {metrics.total_signals === 0 ? (
                <span className="text-[var(--text-muted)]">Add OSINT, URLs, or PDFs</span>
              ) : (
                <>
                  <div className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full bg-blue-500" />
                    <span className="text-[var(--text-secondary)]">Verified</span>
                    <span className="font-semibold">{metrics.total_signals}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full bg-emerald-500" />
                    <span className="text-[var(--text-secondary)]">Delta New</span>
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
              placeholder="Search company, industry, or objective..."
              className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] py-2 pl-9 pr-3 text-sm focus:border-emerald-500 focus:outline-none"
            />
          </div>
          <div className="flex items-center gap-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1 text-xs">
            {[
              { id: "ALL", label: "All" },
              { id: "WAITING_APPROVAL", label: "Waiting HITL" },
              { id: "COMPLETED", label: "Approved" },
              { id: "IDLE", label: "Idle" },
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
            title="Grid View"
          >
            <LayoutGrid className="h-4 w-4" />
          </button>
          <button
            onClick={() => setViewMode("table")}
            className={`rounded-lg p-1.5 ${viewMode === "table" ? "bg-[var(--bg-subtle)] text-[var(--text-primary)]" : "text-[var(--text-muted)]"}`}
            title="Table View"
          >
            <List className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Accounts List / Empty State */}
      {loading ? (
        <div className="flex items-center justify-center rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] py-16 text-sm text-[var(--text-muted)]">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-emerald-500" /> Loading target accounts...
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] px-6 py-16 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-500">
            <Building2 className="h-6 w-6" />
          </div>
          <h3 className="mt-4 text-base font-semibold">
            {accounts.length === 0 ? "Your private workspace is clean (0 Target Accounts)" : "No matching accounts"}
          </h3>
          <p className="mt-1 max-w-md text-xs text-[var(--text-muted)]">
            {accounts.length === 0
              ? "Add your first enterprise target account to harvest live Web/News OSINT, upload Annual Reports, run the LangGraph Multi-Agent workflow, and generate an Executive Pitching Deck."
              : "Try clearing your search or status filter."}
          </p>
          <button
            onClick={() => setModalOpen(true)}
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-600"
          >
            <Plus className="h-4 w-4" /> Add First Target Account
          </button>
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
                        +{acc.delta_signal_count} new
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
                  <div className="mt-0.5 font-semibold">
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
                <span className="truncate text-[11px] text-[var(--text-muted)]">
                  vs {acc.incumbent_competitor || "Incumbent"}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={(e) => handleQuickScan(e, acc.account_id)}
                    disabled={scanningId === acc.account_id}
                    title="Watchlist Delta Scan"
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
                <th className="px-4 py-3">3-Yr Opportunity</th>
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
                  <td className="px-4 py-3.5 text-xs font-semibold">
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

      {/* New Target Account Modal */}
      <AnimatePresence>
        {modalOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          >
            <motion.div
              initial={{ scale: 0.96, opacity: 0, y: 12 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.96, opacity: 0, y: 12 }}
              className="w-full max-w-lg rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 shadow-2xl"
            >
              <div className="flex items-center justify-between mb-5">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-500">
                    <Sparkles className="h-4 w-4" />
                  </div>
                  <div>
                    <h3 className="text-base font-semibold">New Target Account</h3>
                    <p className="text-xs text-[var(--text-muted)]">
                      Create an isolated account intelligence &amp; multi-agent workspace
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-subtle)]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <form onSubmit={handleCreate} className="space-y-4">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Company Name *</label>
                    <input
                      required
                      value={companyName}
                      onChange={(e) => setCompanyName(e.target.value)}
                      placeholder="e.g. PT Bank Mandiri Digital Tbk"
                      className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Industry Sector</label>
                    <select
                      value={industry}
                      onChange={(e) => setIndustry(e.target.value)}
                      className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                    >
                      {INDUSTRIES.map((ind) => (
                        <option key={ind} value={ind}>
                          {ind}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Strategic Pitch Objective</label>
                  <input
                    required
                    value={objective}
                    onChange={(e) => setObjective(e.target.value)}
                    placeholder="e.g. SD-WAN 120 Cabang, Sovereign Cloud DRC & Managed SOC"
                    className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                  />
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Incumbent / Competitor</label>
                    <input
                      value={incumbent}
                      onChange={(e) => setIncumbent(e.target.value)}
                      placeholder="e.g. AWS Direct & Telco Legacy"
                      className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Website URL (Optional)</label>
                    <input
                      value={websiteUrl}
                      onChange={(e) => setWebsiteUrl(e.target.value)}
                      placeholder="https://company.co.id"
                      className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Deliverable Language</label>
                    <select
                      value={outputLang}
                      onChange={(e) => setOutputLang(e.target.value as OutputLanguage)}
                      className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                    >
                      <option value="id">Bahasa Indonesia (Default)</option>
                      <option value="en">Executive English</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Commercial Currency</label>
                    <select
                      value={currency}
                      onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
                      className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                    >
                      <option value="IDR">IDR (Rupiah)</option>
                      <option value="USD">USD (Dollar)</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Initial Account Context / Notes</label>
                  <textarea
                    rows={2}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Optional field notes (e.g. renewal timeline, executive sponsor)..."
                    className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setModalOpen(false)}
                    className="rounded-xl border border-[var(--border-subtle)] px-4 py-2 text-sm font-medium hover:bg-[var(--bg-subtle)]"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-600 disabled:opacity-60"
                  >
                    {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                    Create Account Workspace
                  </button>
                </div>
              </form>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
