"use client";

import React, { useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ArrowLeft,
  Play,
  Radar,
  Globe,
  Link2,
  Upload,
  FileText,
  Trash2,
  CheckCircle2,
  Clock,
  RefreshCw,
  XCircle,
  Sparkles,
  ShieldAlert,
  Swords,
  Presentation,
  Send,
  Webhook,
  Download,
  Copy,
  ArrowRightLeft,
  ChevronDown,
  ChevronUp,
  BookmarkCheck,
  Loader2,
  Cpu,
  Users,
  X,
  Activity,
} from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import type {
  AccountRecord,
  AgentRunState,
  AuditLogEntry,
  CurrencyCode,
  ExecutionMode,
  NodeTrace,
  OutputLanguage,
  SignalItem,
  WebhookConfig,
} from "@/lib/types";
import { api, downloadFile, formatMoney } from "@/lib/api";
import LivePitchDeckPreview from "./LivePitchDeckPreview";

interface AccountWorkspaceViewProps {
  account: AccountRecord;
  signals: SignalItem[];
  runs: AgentRunState[];
  auditLogs: AuditLogEntry[];
  webhooks: WebhookConfig[];
  token: string | null;
  onBack: () => void;
  onRefresh: () => Promise<void>;
  notify: (type: "success" | "error" | "info", msg: string) => void;
}

type WorkspaceTab = "intake" | "graph" | "strategy" | "deck" | "outreach" | "automation";

const TABS: Array<{ id: WorkspaceTab; label: string }> = [
  { id: "intake", label: "1. Intelligence Intake" },
  { id: "graph", label: "2. Live Agent Graph & HITL" },
  { id: "strategy", label: "3. Strategy & MEDDPICC" },
  { id: "deck", label: "4. Pitching Deck" },
  { id: "outreach", label: "5. Outreach & Playbook" },
  { id: "automation", label: "6. Automation & Audit" },
];

const BAR_COLORS = ["#10B981", "#0EA5E9", "#6366F1", "#F59E0B", "#EC4899"];

export default function AccountWorkspaceView({
  account,
  signals,
  runs,
  auditLogs,
  webhooks,
  token,
  onBack,
  onRefresh,
  notify,
}: AccountWorkspaceViewProps) {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>(runs.length > 0 ? "graph" : "intake");
  const [selectedRunId, setSelectedRunId] = useState<string>(runs[0]?.run_id || "");

  // Run Config Controls
  const [execMode, setExecMode] = useState<ExecutionMode>("free_python");
  const [outputLang, setOutputLang] = useState<OutputLanguage>(account.output_language);
  const [currency, setCurrency] = useState<CurrencyCode>(account.currency);
  const [runningAgent, setRunningAgent] = useState(false);

  // Intake Controls
  const [searchQuery, setSearchQuery] = useState(`${account.company_name} transformasi digital ekspansi cloud IT`);
  const [searchingWeb, setSearchingWeb] = useState(false);
  const [urlInput, setUrlInput] = useState(account.website_url || "");
  const [scrapingUrl, setScrapingUrl] = useState(false);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [pasteTitle, setPasteTitle] = useState("Field Intel / Catatan Meeting");
  const [pasteBody, setPasteBody] = useState("");
  const [pasting, setPasting] = useState(false);
  const [scanningWatchlist, setScanningWatchlist] = useState(false);
  const [signalFilter, setSignalFilter] = useState<string>("ALL");

  // Graph & HITL Controls
  const [selectedNode, setSelectedNode] = useState<NodeTrace | null>(null);
  const [hitlIntel, setHitlIntel] = useState("");
  const [hitlNote, setHitlNote] = useState("");
  const [dispatchWebhooks, setDispatchWebhooks] = useState(true);
  const [hitlLoading, setHitlLoading] = useState(false);

  // Progressive disclosure & Evidence Drawer
  const [openCritique, setOpenCritique] = useState<string | null>("RT-01");
  const [inspectedEvidenceId, setInspectedEvidenceId] = useState<string | null>(null);
  const [handoffResult, setHandoffResult] = useState<Record<string, unknown> | null>(null);
  const [handoffLoading, setHandoffLoading] = useState(false);
  const [dispatchingManual, setDispatchingManual] = useState(false);

  const activeRun = useMemo(() => {
    if (runs.length === 0) return null;
    return runs.find((r) => r.run_id === selectedRunId) || runs[0];
  }, [runs, selectedRunId]);

  const filteredSignals = useMemo(() => {
    if (signalFilter === "ALL") return signals;
    if (signalFilter === "DELTA") return signals.filter((s) => s.is_delta);
    return signals.filter((s) => s.source_type === signalFilter);
  }, [signals, signalFilter]);

  const inspectedEvidence =
    inspectedEvidenceId && activeRun?.evidence_map ? activeRun.evidence_map[inspectedEvidenceId] : null;

  // =========================================================================
  // ACTIONS
  // =========================================================================
  const handleWebSearch = async () => {
    setSearchingWeb(true);
    try {
      const res = await api.webSearchSignals(account.account_id, searchQuery, 6, token);
      await onRefresh();
      notify("success", res.message || `Added ${res.new_count} OSINT signals.`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "OSINT search failed");
    } finally {
      setSearchingWeb(false);
    }
  };

  const handleScrapeUrls = async () => {
    const urls = urlInput
      .split(/[\n,]+/)
      .map((u) => u.trim())
      .filter(Boolean);
    if (urls.length === 0) {
      notify("info", "Masukkan minimal 1 URL publik untuk di-scrape.");
      return;
    }
    setScrapingUrl(true);
    try {
      const res = await api.scrapeUrlSignals(account.account_id, urls, token);
      await onRefresh();
      if (res.new_count > 0) {
        notify("success", `Extracted ${res.new_count} signal(s) from URL.`);
      } else {
        notify("info", res.errors[0]?.error || "No new readable signals extracted from URL.");
      }
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "URL scraping failed");
    } finally {
      setScrapingUrl(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;
    setUploadingFile(true);
    try {
      const res = await api.uploadFiles(account.account_id, files, token);
      await onRefresh();
      notify("success", `Parsed ${res.files_processed.length} file(s) -> +${res.new_count} cited signals.`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "File upload failed");
    } finally {
      setUploadingFile(false);
      e.target.value = "";
    }
  };

  const handlePasteIntel = async () => {
    if (pasteBody.trim().length < 10) {
      notify("info", "Tulis minimal 10 karakter intel lapangan / catatan rapat.");
      return;
    }
    setPasting(true);
    try {
      const res = await api.pasteIntel(account.account_id, pasteTitle || "Field Intel", pasteBody.trim(), "field_intel", token);
      setPasteBody("");
      await onRefresh();
      notify("success", `Field Intel saved (+${res.new_count} verified signal).`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to save intel");
    } finally {
      setPasting(false);
    }
  };

  const handleWatchlistScan = async () => {
    setScanningWatchlist(true);
    try {
      const res = await api.watchlistScan(account.account_id, token);
      await onRefresh();
      notify(res.new_signals_found > 0 ? "success" : "info", res.summary);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Watchlist scan failed");
    } finally {
      setScanningWatchlist(false);
    }
  };

  const handleRunAgent = async () => {
    setRunningAgent(true);
    try {
      const res = await api.runAgent(
        account.account_id,
        {
          execution_mode: execMode,
          output_language: outputLang,
          currency,
          auto_osint: signals.length === 0,
        },
        token,
      );
      setSelectedRunId(res.run.run_id);
      setSelectedNode(res.run.node_traces[res.run.node_traces.length - 1] || null);
      await onRefresh();
      setActiveTab("graph");
      notify(
        "success",
        `LangGraph Run v${res.run.version} paused at HITL Gate (Readiness ${res.run.readiness_score}/100, Self-Critique loops: ${res.run.revision_count}).`,
      );
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "LangGraph execution failed");
    } finally {
      setRunningAgent(false);
    }
  };

  const handleHitl = async (decision: "approve" | "revise" | "reject") => {
    if (!activeRun) return;
    if (decision === "revise" && !hitlIntel.trim()) {
      notify("info", "Ketik Field Intel / instruksi revisi terlebih dahulu (misal: 'CFO minta full OpEx, kontrak incumbent habis Q4').");
      return;
    }
    setHitlLoading(true);
    try {
      const res = await api.hitlDecision(
        account.account_id,
        activeRun.run_id,
        {
          decision,
          reviewer_note: hitlNote.trim(),
          field_intel_injection: hitlIntel.trim(),
          dispatch_webhooks: dispatchWebhooks,
        },
        token,
      );
      setSelectedRunId(res.run.run_id);
      setHitlIntel("");
      setHitlNote("");
      await onRefresh();
      if (decision === "approve") {
        notify("success", `HITL Approved! Outbound Sequence generated & ${res.webhooks_dispatched ?? 0} webhook(s) dispatched.`);
      } else if (decision === "revise") {
        notify("success", `Field Intel injected -> LangGraph regenerated Run v${res.run.version} & updated Pitching Deck!`);
      } else {
        notify("info", `Run v${activeRun.version} marked as Rejected.`);
      }
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "HITL decision failed");
    } finally {
      setHitlLoading(false);
    }
  };

  const handleExport = async (kind: "pptx" | "pdf" | "markdown") => {
    if (!activeRun) return;
    const ext = kind === "markdown" ? "md" : kind;
    const safe = account.company_name.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 32);
    try {
      await downloadFile(
        `/api/v1/accounts/${account.account_id}/runs/${activeRun.run_id}/export/${kind}`,
        `${kind === "pptx" ? "PitchDeck" : "AccountPlan"}_${safe}_v${activeRun.version}.${ext}`,
        token,
      );
      notify("success", `Downloaded ${ext.toUpperCase()} deliverable for Run v${activeRun.version}.`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Download failed");
    }
  };

  const handleHandoff = async () => {
    if (!activeRun) return;
    setHandoffLoading(true);
    try {
      const res = await api.handoffToRfp(account.account_id, activeRun.run_id, token);
      setHandoffResult(res.handoff_payload);
      await onRefresh();
      notify("success", res.message);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Handoff failed");
    } finally {
      setHandoffLoading(false);
    }
  };

  const handleManualDispatch = async () => {
    if (!activeRun) return;
    setDispatchingManual(true);
    try {
      const res = await api.dispatchWebhooksManual(account.account_id, activeRun.run_id, token);
      await onRefresh();
      notify("success", `Dispatched ${res.dispatched} webhook(s) with delivery trace.`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Webhook dispatch failed");
    } finally {
      setDispatchingManual(false);
    }
  };

  const copyText = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    notify("success", `${label} copied to clipboard.`);
  };

  const whitespaceChart = useMemo(() => {
    if (!activeRun) return [];
    return activeRun.whitespace_opportunities.map((o) => ({
      treatment: o.treatment,
      value:
        activeRun.currency === "IDR"
          ? Number((o.deal_value_idr / 1_000_000_000).toFixed(2))
          : Number((o.deal_value_usd / 1000).toFixed(1)),
    }));
  }, [activeRun]);

  return (
    <div className="space-y-5">
      {/* Top Workspace Header */}
      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 sm:p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3">
            <button
              onClick={onBack}
              className="mt-0.5 rounded-xl border border-[var(--border-subtle)] p-2 text-[var(--text-muted)] transition hover:border-emerald-500 hover:text-emerald-500"
              title="Back to Accounts"
            >
              <ArrowLeft className="h-4 w-4" />
            </button>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-bold tracking-tight">{account.company_name}</h1>
                <span className="rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 text-[11px] font-medium text-[var(--text-secondary)]">
                  {account.industry}
                </span>
                {activeRun && (
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                      activeRun.status === "COMPLETED"
                        ? "bg-emerald-500/15 text-emerald-500"
                        : activeRun.status === "WAITING_APPROVAL"
                          ? "bg-amber-500/15 text-amber-500"
                          : "bg-[var(--bg-subtle)] text-[var(--text-muted)]"
                    }`}
                  >
                    v{activeRun.version} · {activeRun.status.replace("_", " ")}
                  </span>
                )}
              </div>
              <p className="mt-1 text-xs text-[var(--text-muted)]">
                Objective: {account.objective} · Incumbent: <strong className="text-[var(--text-secondary)]">{account.incumbent_competitor}</strong>
              </p>
            </div>
          </div>

          {/* Execution Bar */}
          <div className="flex flex-wrap items-center gap-2">
            {runs.length > 0 && (
              <select
                value={activeRun?.run_id || ""}
                onChange={(e) => setSelectedRunId(e.target.value)}
                className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-2 text-xs font-medium"
                title="Switch Run Version"
              >
                {runs.map((r) => (
                  <option key={r.run_id} value={r.run_id}>
                    Run v{r.version} ({r.status})
                  </option>
                ))}
              </select>
            )}

            <select
              value={execMode}
              onChange={(e) => setExecMode(e.target.value as ExecutionMode)}
              className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-2 text-xs font-medium"
              title="Execution Engine"
            >
              <option value="free_python">Free Python Agent (Rp 0)</option>
              <option value="live_byok">Live BYOK AI (Vault)</option>
            </select>

            <select
              value={outputLang}
              onChange={(e) => setOutputLang(e.target.value as OutputLanguage)}
              className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-2 text-xs font-medium"
            >
              <option value="id">ID</option>
              <option value="en">EN</option>
            </select>

            <select
              value={currency}
              onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
              className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-2 text-xs font-medium"
            >
              <option value="IDR">IDR</option>
              <option value="USD">USD</option>
            </select>

            <button
              onClick={handleWatchlistScan}
              disabled={scanningWatchlist}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs font-medium hover:border-emerald-500 hover:text-emerald-500"
            >
              {scanningWatchlist ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radar className="h-3.5 w-3.5" />}
              Scan Delta
            </button>

            <button
              onClick={handleRunAgent}
              disabled={runningAgent}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-600 disabled:opacity-60"
            >
              {runningAgent ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              Run LangGraph Agent
            </button>
          </div>
        </div>

        {/* 6 Horizontal Animated Pill Tabs */}
        <div className="mt-5 flex flex-wrap gap-1.5 border-t border-[var(--border-subtle)] pt-4">
          {TABS.map((t) => {
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`relative rounded-xl px-3.5 py-2 text-xs font-medium transition ${
                  active ? "text-white" : "text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="workspaceActiveTab"
                    transition={{ type: "spring", stiffness: 380, damping: 32 }}
                    className="absolute inset-0 rounded-xl bg-emerald-500"
                  />
                )}
                <span className="relative z-10 flex items-center gap-1.5">
                  {t.label}
                  {t.id === "intake" && (
                    <span className={`rounded-full px-1.5 py-0.2 text-[10px] ${active ? "bg-white/20" : "bg-[var(--bg-subtle)]"}`}>
                      {signals.length}
                    </span>
                  )}
                  {t.id === "graph" && activeRun?.status === "WAITING_APPROVAL" && (
                    <span className="h-2 w-2 rounded-full bg-amber-300 animate-pulse" />
                  )}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ===================================================================== */}
      {/* TAB 1: MULTI-SOURCE OSINT & DOCUMENT INTELLIGENCE INTAKE              */}
      {/* ===================================================================== */}
      {activeTab === "intake" && (
        <div className="space-y-5">
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* Auto Web & News OSINT */}
            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Globe className="h-4 w-4 text-emerald-500" /> Auto Web &amp; News OSINT (Free)
                </div>
                <span className="rounded-md bg-emerald-500/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                  DuckDuckGo + News RSS
                </span>
              </div>
              <div className="flex gap-2">
                <input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Company name + keywords..."
                  className="flex-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                />
                <button
                  onClick={handleWebSearch}
                  disabled={searchingWeb}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-600 disabled:opacity-60"
                >
                  {searchingWeb ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radar className="h-3.5 w-3.5" />}
                  Harvest
                </button>
              </div>
            </div>

            {/* Multi-URL Scraper */}
            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Link2 className="h-4 w-4 text-blue-500" /> Multi-URL Live Scraper
                </div>
                <span className="rounded-md bg-blue-500/10 px-2 py-0.5 text-[10px] font-semibold text-blue-500">
                  SSRF Guarded
                </span>
              </div>
              <div className="flex gap-2">
                <input
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  placeholder="https://company.co.id/investor, https://news..."
                  className="flex-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                />
                <button
                  onClick={handleScrapeUrls}
                  disabled={scrapingUrl}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3.5 py-2 text-xs font-semibold hover:border-emerald-500 hover:text-emerald-500 disabled:opacity-60"
                >
                  {scrapingUrl ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Link2 className="h-3.5 w-3.5" />}
                  Scrape
                </button>
              </div>
            </div>

            {/* Multi-Format Document Upload */}
            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Upload className="h-4 w-4 text-indigo-500" /> Upload Annual Report / Public Expose / Data
                </div>
                <span className="text-[11px] text-[var(--text-muted)]">PDF, DOCX, XLSX, CSV, TXT</span>
              </div>
              <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-app)] px-4 py-4 text-xs font-medium text-[var(--text-secondary)] transition hover:border-emerald-500 hover:text-emerald-500">
                {uploadingFile ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" /> Extracting page-cited signals...
                  </>
                ) : (
                  <>
                    <Upload className="h-4 w-4" /> Click to upload 1 or more documents (auto page citations `[Hal. X]`)
                  </>
                )}
                <input
                  type="file"
                  multiple
                  accept=".pdf,.docx,.xlsx,.csv,.txt,.md"
                  onChange={handleFileUpload}
                  className="hidden"
                />
              </label>
            </div>

            {/* Field Intel / Meeting Notes Paste */}
            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <FileText className="h-4 w-4 text-amber-500" /> Add Field Intel / Meeting Notes
                </div>
                <input
                  value={pasteTitle}
                  onChange={(e) => setPasteTitle(e.target.value)}
                  className="w-44 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2 py-1 text-[11px]"
                />
              </div>
              <div className="flex gap-2">
                <textarea
                  rows={2}
                  value={pasteBody}
                  onChange={(e) => setPasteBody(e.target.value)}
                  placeholder="Contoh: Kontrak MPLS incumbent habis Q4, CFO minta full OpEx, CIO fokus audit UU PDP..."
                  className="flex-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                />
                <button
                  onClick={handlePasteIntel}
                  disabled={pasting}
                  className="self-end rounded-xl bg-[var(--bg-subtle)] px-3.5 py-2 text-xs font-semibold hover:bg-emerald-500 hover:text-white transition disabled:opacity-60"
                >
                  {pasting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Add Intel"}
                </button>
              </div>
            </div>
          </div>

          {/* Evidence Signal Library */}
          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <h3 className="text-sm font-semibold">Verified Intelligence Evidence Library ({signals.length})</h3>
                <p className="text-xs text-[var(--text-muted)]">
                  Every signal below becomes a clickable `[E1]` citation inside the LangGraph strategy &amp; Pitching Deck.
                </p>
              </div>
              <div className="flex flex-wrap gap-1 text-xs">
                {[
                  { id: "ALL", label: "All" },
                  { id: "DELTA", label: "Delta New" },
                  { id: "document", label: "Docs" },
                  { id: "news_rss", label: "News" },
                  { id: "web_search", label: "Web" },
                  { id: "field_intel", label: "Field Intel" },
                ].map((f) => (
                  <button
                    key={f.id}
                    onClick={() => setSignalFilter(f.id)}
                    className={`rounded-lg px-2.5 py-1 font-medium transition ${
                      signalFilter === f.id
                        ? "bg-emerald-500 text-white"
                        : "bg-[var(--bg-app)] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            {filteredSignals.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[var(--border-subtle)] py-10 text-center text-xs text-[var(--text-muted)]">
                No signals in this filter yet. Click <strong>Harvest</strong>, upload a PDF, or click <strong>Run LangGraph Agent</strong> to auto-harvest!
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {filteredSignals.map((sig) => (
                  <div
                    key={sig.signal_id}
                    className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4 flex flex-col justify-between gap-2"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                            {sig.source_badge}
                          </span>
                          <span className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 text-[10px] font-medium uppercase text-[var(--text-secondary)]">
                            {sig.category}
                          </span>
                          {sig.is_delta && (
                            <span className="rounded-md bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold text-amber-500">
                              DELTA NEW
                            </span>
                          )}
                        </div>
                        <button
                          onClick={async () => {
                            await api.deleteSignal(account.account_id, sig.signal_id, token);
                            await onRefresh();
                            notify("info", "Signal removed.");
                          }}
                          className="text-[var(--text-muted)] hover:text-rose-500"
                          title="Delete Signal"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <h4 className="mt-2 text-xs font-semibold">{sig.title}</h4>
                      <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">{sig.excerpt}</p>
                    </div>
                    <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-2 text-[10px] text-[var(--text-muted)]">
                      <span className="truncate max-w-[220px] font-mono">{sig.url_or_file || sig.signal_id}</span>
                      <span>Confidence {Math.round(sig.confidence * 100)}%</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ===================================================================== */}
      {/* TAB 2: LIVE LANGGRAPH AGENT EXECUTION GRAPH & HITL APPROVAL GATE      */}
      {/* ===================================================================== */}
      {activeTab === "graph" && (
        <div className="space-y-5">
          {!activeRun ? (
            <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] py-14 text-center">
              <Cpu className="mx-auto h-10 w-10 text-emerald-500" />
              <h3 className="mt-3 text-base font-semibold">LangGraph Multi-Agent Workflow Ready</h3>
              <p className="mx-auto mt-1 max-w-md text-xs text-[var(--text-muted)]">
                Launch the 5-node stateful graph (`Harvester` → `Strategist` → `Red-Team Critic` ↔ Self-Revision Loop → `Pitch Deck` → `HITL Approval Gate`).
              </p>
              <button
                onClick={handleRunAgent}
                disabled={runningAgent}
                className="mt-5 inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-5 py-2.5 text-xs font-semibold text-white hover:bg-emerald-600"
              >
                {runningAgent ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                Execute LangGraph Workflow
              </button>
            </div>
          ) : (
            <>
              {/* Visual Stateful Graph Pipeline */}
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                  <div>
                    <h3 className="text-sm font-semibold">LangGraph Execution Trace — Run v{activeRun.version}</h3>
                    <p className="text-xs text-[var(--text-muted)]">
                      Engine: <span className="font-mono text-emerald-500">{activeRun.llm_provider_used}</span> · Self-Critique Loops:{" "}
                      <strong>{activeRun.revision_count}</strong> · PII Redacted: <strong>{activeRun.pii_redacted_count}</strong> · Click any node to inspect trace.
                    </p>
                  </div>
                  <div className="rounded-xl bg-emerald-500/10 px-3 py-1.5 text-xs font-bold text-emerald-500">
                    Readiness Score: {activeRun.readiness_score}/100
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
                  {activeRun.node_traces.map((trace, i) => {
                    const isSelected = selectedNode?.node_id === trace.node_id;
                    return (
                      <motion.button
                        key={`${trace.node_id}-${i}`}
                        whileHover={{ y: -2 }}
                        onClick={() => setSelectedNode(trace)}
                        className={`text-left rounded-2xl border p-4 transition ${
                          isSelected
                            ? "border-emerald-500 bg-emerald-500/5"
                            : "border-[var(--border-subtle)] bg-[var(--bg-app)] hover:border-emerald-500/50"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[11px] font-mono text-[var(--text-muted)]">Step 0{i + 1}</span>
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              trace.status === "completed"
                                ? "bg-emerald-500/15 text-emerald-500"
                                : trace.status === "waiting"
                                  ? "bg-amber-500/15 text-amber-500"
                                  : trace.status === "looped"
                                    ? "bg-indigo-500/15 text-indigo-400"
                                    : "bg-rose-500/15 text-rose-500"
                            }`}
                          >
                            {trace.status === "completed" && <CheckCircle2 className="h-3 w-3" />}
                            {trace.status === "waiting" && <Clock className="h-3 w-3" />}
                            {trace.status === "looped" && <RefreshCw className="h-3 w-3" />}
                            {trace.status}
                          </span>
                        </div>
                        <div className="mt-2 text-xs font-semibold">{trace.node_name}</div>
                        <p className="mt-1 line-clamp-2 text-[11px] text-[var(--text-muted)]">{trace.summary}</p>
                        <div className="mt-3 flex items-center justify-between text-[10px] text-[var(--text-muted)]">
                          <span>{trace.tools_used.length} tool(s)</span>
                          <span className="font-mono">{trace.duration_ms} ms</span>
                        </div>
                      </motion.button>
                    );
                  })}
                </div>

                {/* Selected Node Trace Drawer */}
                {selectedNode && (
                  <div className="mt-4 rounded-xl border border-emerald-500/30 bg-[var(--bg-app)] p-4">
                    <div className="flex items-center justify-between">
                      <div className="text-xs font-semibold text-emerald-500">{selectedNode.node_name} — Execution Detail</div>
                      <span className="font-mono text-[11px] text-[var(--text-muted)]">{selectedNode.duration_ms} ms</span>
                    </div>
                    <p className="mt-1.5 text-xs text-[var(--text-secondary)]">{selectedNode.summary}</p>
                    <div className="mt-3 flex flex-wrap items-center gap-1.5">
                      <span className="text-[10px] uppercase text-[var(--text-muted)]">Tools:</span>
                      {selectedNode.tools_used.map((tool) => (
                        <span key={tool} className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[10px]">
                          {tool}
                        </span>
                      ))}
                      {selectedNode.evidence_ids.map((eid) => (
                        <button
                          key={eid}
                          onClick={() => setInspectedEvidenceId(eid)}
                          className="rounded-md bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-500 hover:bg-emerald-500 hover:text-white"
                        >
                          {eid}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* HUMAN-IN-THE-LOOP (HITL) APPROVAL & FIELD INTEL STEERING GATE */}
              <div
                className={`rounded-2xl border p-5 ${
                  activeRun.status === "WAITING_APPROVAL"
                    ? "border-amber-500/50 bg-amber-500/5"
                    : activeRun.status === "COMPLETED"
                      ? "border-emerald-500/40 bg-emerald-500/5"
                      : "border-[var(--border-subtle)] bg-[var(--bg-surface)]"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    {activeRun.status === "WAITING_APPROVAL" ? (
                      <Clock className="h-5 w-5 text-amber-500" />
                    ) : activeRun.status === "COMPLETED" ? (
                      <CheckCircle2 className="h-5 w-5 text-emerald-500" />
                    ) : (
                      <XCircle className="h-5 w-5 text-rose-500" />
                    )}
                    <div>
                      <h3 className="text-sm font-semibold">
                        {activeRun.status === "WAITING_APPROVAL"
                          ? "Human-in-the-Loop (HITL) Approval Gate — Action Required"
                          : activeRun.status === "COMPLETED"
                            ? "HITL Approved — Outreach & Automation Dispatched"
                            : `Run v${activeRun.version} Status: ${activeRun.status}`}
                      </h3>
                      <p className="text-xs text-[var(--text-muted)]">
                        {activeRun.status === "WAITING_APPROVAL"
                          ? "Inspect Strategy & Pitch Deck first, inject insider Field Intel to regenerate v+1, or Approve to unlock Outreach & fire Webhooks."
                          : activeRun.reviewer_note || "Human review recorded in immutable audit trail."}
                      </p>
                    </div>
                  </div>
                </div>

                {activeRun.status === "WAITING_APPROVAL" && (
                  <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
                    {/* Left: Inject Field Intel & Versioned Re-Run */}
                    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-3">
                      <div className="text-xs font-semibold">Option A · Inject Insider Field Intel &amp; Re-Run (v{activeRun.version + 1})</div>
                      <textarea
                        rows={3}
                        value={hitlIntel}
                        onChange={(e) => setHitlIntel(e.target.value)}
                        placeholder="Contoh: CFO baru anti-CapEx dan minta full OpEx MRC 36 bulan. Kontrak telco incumbent berakhir Q3..."
                        className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 text-xs focus:border-emerald-500 focus:outline-none"
                      />
                      <button
                        onClick={() => handleHitl("revise")}
                        disabled={hitlLoading}
                        className="inline-flex items-center gap-2 rounded-xl border border-indigo-500/40 bg-indigo-500/10 px-4 py-2 text-xs font-semibold text-indigo-400 hover:bg-indigo-500 hover:text-white transition disabled:opacity-60"
                      >
                        {hitlLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                        Inject Field Intel &amp; Re-Run Agent
                      </button>
                    </div>

                    {/* Right: Approve & Execute Automation */}
                    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-3">
                      <div className="text-xs font-semibold">Option B · Approve Strategy &amp; Dispatch Downstream Actions</div>
                      <input
                        value={hitlNote}
                        onChange={(e) => setHitlNote(e.target.value)}
                        placeholder="Optional approval note (e.g. Approved for CIO meeting next Tuesday)"
                        className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                      />
                      <label className="flex cursor-pointer items-center gap-2 text-xs text-[var(--text-secondary)]">
                        <input
                          type="checkbox"
                          checked={dispatchWebhooks}
                          onChange={(e) => setDispatchWebhooks(e.target.checked)}
                          className="h-4 w-4 accent-emerald-500"
                        />
                        Auto-dispatch to {webhooks.filter((w) => w.enabled).length} enabled Webhook(s) (Slack / CRM / Teams)
                      </label>
                      <div className="flex flex-wrap gap-2 pt-1">
                        <button
                          onClick={() => handleHitl("approve")}
                          disabled={hitlLoading}
                          className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600 disabled:opacity-60"
                        >
                          {hitlLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                          Approve &amp; Dispatch
                        </button>
                        <button
                          onClick={() => handleHitl("reject")}
                          disabled={hitlLoading}
                          className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/30 px-3.5 py-2 text-xs font-medium text-rose-500 hover:bg-rose-500/10"
                        >
                          <XCircle className="h-3.5 w-3.5" /> Reject
                        </button>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      )}

      {/* ===================================================================== */}
      {/* TAB 3: STRATEGY, MEDDPICC, BUYING COMMITTEE & COMPETITOR BATTLECARD   */}
      {/* ===================================================================== */}
      {activeTab === "strategy" && (
        <div className="space-y-5">
          {!activeRun ? (
            <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] py-12 text-center text-xs text-[var(--text-muted)]">
              Run the LangGraph Agent first to generate MEDDPICC, Buying Committee, White-Space Matrix &amp; Battlecard.
            </div>
          ) : (
            <>
              {/* Executive Summary + 3 Financial Pills */}
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-500">
                    <Sparkles className="h-4 w-4" /> Executive Account Point-of-View
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="rounded-lg bg-emerald-500/15 px-3 py-1 font-bold text-emerald-500">
                      3-Yr Opportunity: {formatMoney(activeRun.total_opportunity_idr, activeRun.currency)}
                    </span>
                    <span className="rounded-lg bg-rose-500/15 px-3 py-1 font-bold text-rose-400">
                      Cost of Inaction: {formatMoney(activeRun.cost_of_inaction_idr, activeRun.currency)}
                    </span>
                    <span className="rounded-lg bg-[var(--bg-subtle)] px-3 py-1 font-bold">
                      MEDDPICC: {activeRun.meddpicc?.overall_score ?? activeRun.readiness_score}/100
                    </span>
                  </div>
                </div>
                <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">{activeRun.executive_summary}</p>
              </div>

              {/* MEDDPICC 8-Dimension Visual Grid */}
              {activeRun.meddpicc && (
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h3 className="text-sm font-semibold">MEDDPICC Enterprise Qualification Matrix</h3>
                      <p className="text-xs text-[var(--text-muted)]">
                        Tier: <strong className="text-emerald-500">{activeRun.meddpicc.qualification_tier}</strong> · Click `[E1]` tags to inspect source proof.
                      </p>
                    </div>
                    <div className="text-xl font-bold text-emerald-500">{activeRun.meddpicc.overall_score}/100</div>
                  </div>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
                    {activeRun.meddpicc.dimensions.map((d) => (
                      <div key={d.key} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5">
                        <div className="flex items-center justify-between text-xs font-semibold">
                          <span>{d.label}</span>
                          <span
                            className={
                              d.score >= 80 ? "text-emerald-500" : d.score >= 62 ? "text-amber-500" : "text-rose-500"
                            }
                          >
                            {d.score}%
                          </span>
                        </div>
                        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                          <div
                            className={`h-full rounded-full ${
                              d.score >= 80 ? "bg-emerald-500" : d.score >= 62 ? "bg-amber-500" : "bg-rose-500"
                            }`}
                            style={{ width: `${d.score}%` }}
                          />
                        </div>
                        <p className="mt-2 text-[11px] leading-relaxed text-[var(--text-secondary)]">{d.finding}</p>
                        <div className="mt-2 flex flex-wrap items-center gap-1">
                          {d.evidence_refs.map((eid) => (
                            <button
                              key={eid}
                              onClick={() => setInspectedEvidenceId(eid)}
                              className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-500 hover:bg-emerald-500 hover:text-white"
                            >
                              {eid}
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* White-Space Multi-Treatment Matrix + Recharts Bar Chart */}
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="lg:col-span-7 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                  <h3 className="text-sm font-semibold mb-3">White-Space Solution Mapping (Synced with Rate Card Treatments)</h3>
                  <div className="space-y-2.5">
                    {activeRun.whitespace_opportunities.map((o, idx) => (
                      <div key={idx} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                              {o.treatment}
                            </span>
                            <span className="text-xs font-semibold">{o.solution_name}</span>
                          </div>
                          <span className="text-xs font-bold text-emerald-500">
                            {formatMoney(o.deal_value_idr, activeRun.currency)}
                          </span>
                        </div>
                        <p className="mt-1.5 text-[11px] text-[var(--text-secondary)]">{o.rationale}</p>
                        <div className="mt-2 flex flex-wrap items-center justify-between text-[10px] text-[var(--text-muted)]">
                          <span>
                            SKU: <strong className="font-mono">{o.matched_sku}</strong> · {o.billing_model} · {o.phase}
                          </span>
                          <div className="flex gap-1">
                            {o.evidence_refs.map((eid) => (
                              <button
                                key={eid}
                                onClick={() => setInspectedEvidenceId(eid)}
                                className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono font-semibold text-emerald-500"
                              >
                                {eid}
                              </button>
                            ))}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="lg:col-span-5 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 flex flex-col">
                  <h3 className="text-sm font-semibold">
                    3-Year Opportunity Sizing ({activeRun.currency === "IDR" ? "Miliar IDR" : "K USD"})
                  </h3>
                  <p className="text-xs text-[var(--text-muted)] mb-4">Commercial breakdown across enterprise treatments</p>
                  <div className="flex-1 min-h-[240px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={whitespaceChart} margin={{ top: 8, right: 8, left: -12, bottom: 4 }}>
                        <XAxis dataKey="treatment" tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
                        <YAxis tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
                        <Tooltip
                          contentStyle={{
                            background: "var(--bg-surface)",
                            border: "1px solid var(--border-subtle)",
                            borderRadius: "10px",
                            fontSize: "12px",
                          }}
                        />
                        <Bar dataKey="value" radius={[8, 8, 0, 0]}>
                          {whitespaceChart.map((_, bi) => (
                            <Cell key={bi} fill={BAR_COLORS[bi % BAR_COLORS.length]} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              {/* Buying Committee Persona Cards */}
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                <div className="flex items-center gap-2 mb-4">
                  <Users className="h-4 w-4 text-emerald-500" />
                  <h3 className="text-sm font-semibold">Enterprise Buying Committee Persona Map</h3>
                </div>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {activeRun.buying_committee.map((p) => (
                    <div key={p.role} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4">
                      <div className="flex items-center justify-between gap-2">
                        <div>
                          <div className="text-sm font-semibold">{p.role}</div>
                          <div className="text-[11px] text-[var(--text-muted)]">{p.title}</div>
                        </div>
                        <span className="rounded-full bg-blue-500/15 px-2.5 py-0.5 text-[10px] font-semibold text-blue-400">
                          {p.influence}
                        </span>
                      </div>
                      <div className="mt-3 rounded-lg bg-emerald-500/10 p-2.5 text-xs text-emerald-500">
                        <strong>Value Hook:</strong> {p.value_hook}
                      </div>
                      <ul className="mt-2.5 space-y-1 text-xs text-[var(--text-secondary)]">
                        {p.pain_points.map((pt, idx) => (
                          <li key={idx}>• {pt}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </div>

              {/* Red-Team Objections & Incumbent Battlecard (Progressive Disclosure) */}
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                {activeRun.battlecard && (
                  <div className="lg:col-span-6 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
                    <div className="flex items-center gap-2">
                      <Swords className="h-4 w-4 text-rose-500" />
                      <h3 className="text-sm font-semibold">
                        Incumbent Battlecard vs {activeRun.battlecard.incumbent_name}
                      </h3>
                    </div>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
                      <div className="rounded-xl bg-[var(--bg-app)] p-3">
                        <div className="font-semibold text-amber-500 mb-1.5">Incumbent Strengths</div>
                        {activeRun.battlecard.incumbent_strengths.map((s, i) => (
                          <div key={i} className="mt-1 text-[var(--text-secondary)]">• {s}</div>
                        ))}
                      </div>
                      <div className="rounded-xl bg-[var(--bg-app)] p-3">
                        <div className="font-semibold text-emerald-500 mb-1.5">Vulnerabilities to Exploit</div>
                        {activeRun.battlecard.incumbent_vulnerabilities.map((s, i) => (
                          <div key={i} className="mt-1 text-[var(--text-secondary)]">• {s}</div>
                        ))}
                      </div>
                    </div>
                    <div className="rounded-xl bg-[var(--bg-app)] p-3 text-xs">
                      <div className="font-semibold text-emerald-500 mb-1">Displacement Plays</div>
                      {activeRun.battlecard.displacement_plays.map((p, i) => (
                        <div key={i} className="mt-1 text-[var(--text-secondary)]">▸ {p}</div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="lg:col-span-6 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-2.5">
                  <div className="flex items-center gap-2 mb-1">
                    <ShieldAlert className="h-4 w-4 text-amber-500" />
                    <h3 className="text-sm font-semibold">Red-Team Objections &amp; Landmine Questions</h3>
                  </div>
                  {activeRun.red_team_critiques.map((rt) => {
                    const isOpen = openCritique === rt.critique_id;
                    return (
                      <div key={rt.critique_id} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] overflow-hidden">
                        <button
                          onClick={() => setOpenCritique(isOpen ? null : rt.critique_id)}
                          className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold"
                        >
                          <span className="flex items-center gap-2">
                            <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] text-rose-400">
                              {rt.persona}
                            </span>
                            <span className="line-clamp-1">{rt.challenge}</span>
                          </span>
                          {isOpen ? <ChevronUp className="h-4 w-4 shrink-0" /> : <ChevronDown className="h-4 w-4 shrink-0" />}
                        </button>
                        {isOpen && (
                          <div className="border-t border-[var(--border-subtle)] px-4 py-3 space-y-2 text-xs">
                            <p className="text-[var(--text-secondary)]">
                              <strong className="text-emerald-500">Counter-Argument:</strong> {rt.counter_argument}
                            </p>
                            <p className="text-[var(--text-secondary)]">
                              <strong className="text-amber-500">Landmine Question:</strong> &ldquo;{rt.landmine_question}&rdquo;
                            </p>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* ===================================================================== */}
      {/* TAB 4: LIVE INTERACTIVE 7-SLIDE PROACTIVE PITCHING DECK               */}
      {/* ===================================================================== */}
      {activeTab === "deck" &&
        (activeRun ? (
          <LivePitchDeckPreview
            companyName={account.company_name}
            run={activeRun}
            onDownloadPptx={() => handleExport("pptx")}
            onInspectEvidence={(eid) => setInspectedEvidenceId(eid)}
          />
        ) : (
          <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] py-12 text-center text-xs text-[var(--text-muted)]">
            <Presentation className="mx-auto h-8 w-8 mb-2" />
            Run LangGraph Agent to generate the 7-slide Proactive Executive Pitching Deck.
          </div>
        ))}

      {/* ===================================================================== */}
      {/* TAB 5: OUTREACH SEQUENCE & C-LEVEL DISCOVERY PLAYBOOK                 */}
      {/* ===================================================================== */}
      {activeTab === "outreach" && (
        <div className="space-y-5">
          {!activeRun || !activeRun.outbound_sequence ? (
            <div className="rounded-2xl border border-amber-500/40 bg-amber-500/5 p-8 text-center">
              <Clock className="mx-auto h-8 w-8 text-amber-500" />
              <h3 className="mt-3 text-sm font-semibold">Locked Behind Human-in-the-Loop (HITL) Approval</h3>
              <p className="mx-auto mt-1 max-w-md text-xs text-[var(--text-muted)]">
                For enterprise safety, outbound emails, LinkedIn DMs, WhatsApp executive briefs, and C-Level Discovery Playbooks only generate after an architect approves the strategy at the HITL Gate.
              </p>
              <button
                onClick={() => setActiveTab("graph")}
                className="mt-4 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600"
              >
                Go to HITL Approval Gate
              </button>
            </div>
          ) : (
            <>
              {/* Multi-Channel Outbound Sequence */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                {/* Executive Email */}
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold uppercase text-emerald-500">1. Executive Email</span>
                      <button
                        onClick={() =>
                          copyText(
                            `Subject: ${activeRun.outbound_sequence!.executive_email_subject}\n\n${activeRun.outbound_sequence!.executive_email_body}`,
                            "Executive Email",
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2 py-1 text-[11px] hover:border-emerald-500 hover:text-emerald-500"
                      >
                        <Copy className="h-3 w-3" /> Copy
                      </button>
                    </div>
                    <div className="mt-2 rounded-lg bg-[var(--bg-app)] px-2.5 py-1.5 text-xs font-semibold">
                      {activeRun.outbound_sequence.executive_email_subject}
                    </div>
                    <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-[var(--text-secondary)]">
                      {activeRun.outbound_sequence.executive_email_body}
                    </pre>
                  </div>
                </div>

                {/* LinkedIn DM */}
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold uppercase text-blue-400">2. LinkedIn C-Level DM</span>
                      <button
                        onClick={() => copyText(activeRun.outbound_sequence!.linkedin_dm, "LinkedIn DM")}
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2 py-1 text-[11px] hover:border-emerald-500 hover:text-emerald-500"
                      >
                        <Copy className="h-3 w-3" /> Copy
                      </button>
                    </div>
                    <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                      {activeRun.outbound_sequence.linkedin_dm}
                    </p>
                  </div>
                </div>

                {/* WhatsApp Executive Brief */}
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold uppercase text-emerald-400">3. WhatsApp Exec Brief</span>
                      <button
                        onClick={() => copyText(activeRun.outbound_sequence!.whatsapp_brief, "WhatsApp Brief")}
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2 py-1 text-[11px] hover:border-emerald-500 hover:text-emerald-500"
                      >
                        <Copy className="h-3 w-3" /> Copy
                      </button>
                    </div>
                    <pre className="mt-3 whitespace-pre-wrap font-sans text-xs leading-relaxed text-[var(--text-secondary)]">
                      {activeRun.outbound_sequence.whatsapp_brief}
                    </pre>
                  </div>
                </div>
              </div>

              {/* Discovery Call Playbook */}
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                <div className="flex items-center gap-2 mb-4">
                  <Send className="h-4 w-4 text-emerald-500" />
                  <h3 className="text-sm font-semibold">C-Level Discovery Call Playbook</h3>
                </div>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {activeRun.discovery_playbook.map((item, idx) => (
                    <div key={idx} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4 space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-sm">{item.persona}</span>
                        <span className="text-[11px] text-emerald-500">{item.influence}</span>
                      </div>
                      <div className="text-[var(--text-secondary)]">
                        <strong>Opening Hook:</strong> {item.opening_hook}
                      </div>
                      <div>
                        <div className="font-semibold text-[var(--text-primary)] mb-1">Must-Ask Questions:</div>
                        {item.must_ask_questions.map((q, qi) => (
                          <div key={qi} className="mt-1 text-[var(--text-secondary)]">• {q}</div>
                        ))}
                      </div>
                      {item.landmine_to_drop && (
                        <div className="rounded-lg bg-amber-500/10 p-2 text-[11px] text-amber-400">
                          <strong>Landmine Trap:</strong> {item.landmine_to_drop}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* ===================================================================== */}
      {/* TAB 6: CROSS-APP HANDOFF, EXPORTS, WEBHOOK LOGS & AUDIT TRAIL         */}
      {/* ===================================================================== */}
      {activeTab === "automation" && (
        <div className="space-y-5">
          {activeRun && (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
              {/* 1-Click Cross-App Handoff to App #1 */}
              <div className="lg:col-span-6 rounded-2xl border border-emerald-500/40 bg-emerald-500/5 p-5 space-y-3">
                <div className="flex items-center gap-2 text-sm font-semibold text-emerald-500">
                  <ArrowRightLeft className="h-4 w-4" /> Ecosystem Bridge → App #1 (Enterprise RFP Architect)
                </div>
                <p className="text-xs text-[var(--text-secondary)]">
                  Pitching berhasil dan klien mengundang tender/KAK/TOR? Klik tombol di bawah untuk mengirim strategi, Buying Committee, bukti OSINT, &amp; estimasi nilai langsung ke tabel Supabase `public.rfp_projects` Aplikasi #1!
                </p>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={handleHandoff}
                    disabled={handoffLoading}
                    className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600 disabled:opacity-60"
                  >
                    {handoffLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ArrowRightLeft className="h-3.5 w-3.5" />}
                    Handoff to Enterprise RFP Architect
                  </button>
                  {activeRun.handoff_rfp_project_id && (
                    <span className="rounded-lg bg-[var(--bg-surface)] px-2.5 py-1.5 font-mono text-[11px] text-emerald-500">
                      Seeded: {activeRun.handoff_rfp_project_id}
                    </span>
                  )}
                </div>
                {handoffResult && (
                  <pre className="max-h-36 overflow-auto rounded-xl bg-[var(--bg-surface)] p-3 font-mono text-[10px] text-[var(--text-secondary)]">
                    {JSON.stringify(handoffResult, null, 2)}
                  </pre>
                )}
              </div>

              {/* Export Center */}
              <div className="lg:col-span-6 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Download className="h-4 w-4 text-emerald-500" /> Executive Deliverable Export Center (Run v{activeRun.version})
                </div>
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                  <button
                    onClick={() => handleExport("pptx")}
                    className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 text-left transition hover:border-emerald-500"
                  >
                    <div className="text-xs font-semibold">Pitch Deck (.pptx)</div>
                    <div className="mt-0.5 text-[10px] text-[var(--text-muted)]">7 Slides 16:9 + Chart</div>
                  </button>
                  <button
                    onClick={() => handleExport("pdf")}
                    className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 text-left transition hover:border-emerald-500"
                  >
                    <div className="text-xs font-semibold">Account Plan (.pdf)</div>
                    <div className="mt-0.5 text-[10px] text-[var(--text-muted)]">A4 Executive Brief</div>
                  </button>
                  <button
                    onClick={() => handleExport("markdown")}
                    className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 text-left transition hover:border-emerald-500"
                  >
                    <div className="text-xs font-semibold">Brief (.md)</div>
                    <div className="mt-0.5 text-[10px] text-[var(--text-muted)]">Notion / Wiki Ready</div>
                  </button>
                </div>
                <div className="pt-1">
                  <button
                    onClick={handleManualDispatch}
                    disabled={dispatchingManual}
                    className="inline-flex items-center gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3.5 py-2 text-xs font-semibold hover:border-emerald-500 hover:text-emerald-500"
                  >
                    {dispatchingManual ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Webhook className="h-3.5 w-3.5" />}
                    Trigger / Re-Test Enabled Webhooks
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Webhook Delivery Logs */}
          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
            <div className="flex items-center gap-2 mb-3">
              <Webhook className="h-4 w-4 text-emerald-500" />
              <h3 className="text-sm font-semibold">Webhook Automation Delivery Trace</h3>
            </div>
            {!activeRun || activeRun.webhook_deliveries.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">
                No webhooks dispatched yet for this run. Approve at the HITL Gate or click &ldquo;Trigger / Re-Test Enabled Webhooks&rdquo;.
              </p>
            ) : (
              <div className="space-y-2.5">
                {activeRun.webhook_deliveries.map((d) => (
                  <div key={d.delivery_id} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-emerald-500">
                          {d.channel}
                        </span>
                        <span className="font-semibold">{d.webhook_name}</span>
                        <span
                          className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                            d.status === "failed" ? "bg-rose-500/15 text-rose-500" : "bg-emerald-500/15 text-emerald-500"
                          }`}
                        >
                          HTTP {d.http_status} · {d.status}
                        </span>
                      </div>
                      <span className="font-mono text-[11px] text-[var(--text-muted)]">{d.latency_ms} ms</span>
                    </div>
                    <p className="mt-1.5 text-[11px] text-[var(--text-secondary)]">{d.response_message}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Account Audit Logs */}
          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
            <div className="flex items-center gap-2 mb-3">
              <Activity className="h-4 w-4 text-emerald-500" />
              <h3 className="text-sm font-semibold">Immutable Account Audit Trail ({auditLogs.length})</h3>
            </div>
            <div className="max-h-64 overflow-y-auto divide-y divide-[var(--border-subtle)] text-xs">
              {auditLogs.map((log) => (
                <div key={log.log_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-500">
                      {log.action}
                    </span>
                    <span className="text-[var(--text-secondary)]">{log.detail}</span>
                  </div>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    {log.actor} · {new Date(log.timestamp).toLocaleTimeString()}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Evidence Citation Drawer Modal (Click any [E1] badge anywhere in Workspace!) */}
      <AnimatePresence>
        {inspectedEvidence && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setInspectedEvidenceId(null)}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4"
          >
            <motion.div
              initial={{ scale: 0.96, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.96, opacity: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="w-full max-w-lg rounded-2xl border border-emerald-500/40 bg-[var(--bg-surface)] p-5 shadow-2xl"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-2">
                  <BookmarkCheck className="h-5 w-5 text-emerald-500" />
                  <div>
                    <div className="font-mono text-xs font-bold text-emerald-500">
                      [{inspectedEvidence.id}] · {inspectedEvidence.badge}
                    </div>
                    <h4 className="text-sm font-semibold">{inspectedEvidence.title}</h4>
                  </div>
                </div>
                <button
                  onClick={() => setInspectedEvidenceId(null)}
                  className="rounded-lg p-1 text-[var(--text-muted)] hover:bg-[var(--bg-subtle)]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <p className="mt-3 rounded-xl bg-[var(--bg-app)] p-3.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                {inspectedEvidence.excerpt}
              </p>
              <div className="mt-3 flex items-center justify-between text-[11px] text-[var(--text-muted)]">
                <span className="truncate font-mono">{inspectedEvidence.url_or_file}</span>
                <span className="uppercase">{inspectedEvidence.category}</span>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
