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
  CalendarPlus,
  Mail,
  MessageCircle,
  Zap,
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
  WatchRule,
  WebhookConfig,
} from "@/lib/types";
import { api, downloadFile, formatMoney } from "@/lib/api";
import LivePitchDeckPreview from "./LivePitchDeckPreview";

interface AccountWorkspaceViewProps {
  account: AccountRecord;
  signals: SignalItem[];
  runs: AgentRunState[];
  auditLogs: AuditLogEntry[];
  watchRule: WatchRule | null;
  webhooks: WebhookConfig[];
  token: string | null;
  onBack: () => void;
  onRefresh: () => Promise<void>;
  notify: (type: "success" | "error" | "info", msg: string) => void;
}

type WorkspaceTab = "strategy" | "deck" | "graph" | "intake" | "outreach" | "automation";

const TABS: Array<{ id: WorkspaceTab; label: string }> = [
  { id: "strategy", label: "1. Account Plan & Strategy" },
  { id: "deck", label: "2. Pitching Deck (.pptx)" },
  { id: "graph", label: "3. Agent Graph & HITL" },
  { id: "intake", label: "4. Intelligence & Docs" },
  { id: "outreach", label: "5. Outreach & Calendar" },
  { id: "automation", label: "6. Automation & Audit" },
];

const BAR_COLORS = ["#10B981", "#2563EB", "#6366F1", "#D97706", "#E11D48"];

export default function AccountWorkspaceView({
  account,
  signals,
  runs,
  auditLogs,
  watchRule,
  webhooks,
  token,
  onBack,
  onRefresh,
  notify,
}: AccountWorkspaceViewProps) {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>(runs.length > 0 ? "strategy" : "intake");
  const [selectedRunId, setSelectedRunId] = useState<string>(runs[0]?.run_id || "");

  // Run Config Controls
  const [execMode, setExecMode] = useState<ExecutionMode>("free_python");
  const [outputLang, setOutputLang] = useState<OutputLanguage>(account.output_language);
  const [currency, setCurrency] = useState<CurrencyCode>(account.currency);
  const [runningAgent, setRunningAgent] = useState(false);

  // Intake Controls
  const [searchQuery, setSearchQuery] = useState(`"${account.company_name}" transformasi digital ekspansi cloud IT`);
  const [searchingWeb, setSearchingWeb] = useState(false);
  const [urlInput, setUrlInput] = useState(account.website_url || "");
  const [scrapingUrl, setScrapingUrl] = useState(false);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [pasteTitle, setPasteTitle] = useState("Field Intel / Catatan Meeting");
  const [pasteBody, setPasteBody] = useState("");
  const [pasting, setPasting] = useState(false);
  const [signalFilter, setSignalFilter] = useState<string>("ALL");

  // Automation Schedule Controls
  const [intervalHours, setIntervalHours] = useState<number>(watchRule?.interval_hours ?? 24);
  const [autoWebhookDelta, setAutoWebhookDelta] = useState<boolean>(Boolean(watchRule?.auto_webhook_on_delta ?? 1));
  const [savingSchedule, setSavingSchedule] = useState(false);
  const [triggeringAuto, setTriggeringAuto] = useState(false);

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
      notify(res.new_count > 0 ? "success" : "info", res.new_count > 0 ? `Extracted ${res.new_count} signal(s).` : res.errors[0]?.error || "No readable text found.");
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
      notify("info", "Tulis minimal 10 karakter intel lapangan.");
      return;
    }
    setPasting(true);
    try {
      const res = await api.pasteIntel(account.account_id, pasteTitle || "Field Intel", pasteBody.trim(), "field_intel", token);
      setPasteBody("");
      await onRefresh();
      notify("success", `Field Intel saved (+${res.new_count} signal).`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to save intel");
    } finally {
      setPasting(false);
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
      setActiveTab("strategy");
      notify(
        "success",
        `Account Plan & Pitch Deck v${res.run.version} ready! (Readiness ${res.run.readiness_score}/100 · Engine: ${res.run.llm_provider_used})`,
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
      notify("info", "Ketik Field Intel / instruksi revisi terlebih dahulu.");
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
        notify("success", `Approved! Outreach, Calendar Invite (.ics) unlocked & ${res.webhooks_dispatched ?? 0} webhook(s) dispatched.`);
      } else if (decision === "revise") {
        notify("success", `Field Intel injected -> Regenerated Account Plan & Pitch Deck v${res.run.version}!`);
      } else {
        notify("info", `Run v${activeRun.version} rejected.`);
      }
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "HITL decision failed");
    } finally {
      setHitlLoading(false);
    }
  };

  const handleExport = async (kind: "pptx" | "pdf" | "markdown" | "calendar-ics") => {
    if (!activeRun) return;
    const safe = account.company_name.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 32);
    const nameMap = {
      pptx: `Executive_PitchDeck_${safe}_v${activeRun.version}.pptx`,
      pdf: `Strategic_Account_Plan_${safe}_v${activeRun.version}.pdf`,
      markdown: `Strategic_Account_Plan_${safe}_v${activeRun.version}.md`,
      "calendar-ics": `Discovery_Call_${safe}.ics`,
    };
    try {
      await downloadFile(
        `/api/v1/accounts/${account.account_id}/runs/${activeRun.run_id}/export/${kind}`,
        nameMap[kind],
        token,
      );
      notify("success", `Downloaded ${nameMap[kind]}`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Download failed");
    }
  };

  const handleSaveSchedule = async () => {
    setSavingSchedule(true);
    try {
      await api.setWatchSchedule(
        account.account_id,
        { interval_hours: intervalHours, auto_webhook_on_delta: autoWebhookDelta },
        token,
      );
      await onRefresh();
      notify("success", intervalHours > 0 ? `Auto-Monitor scheduled every ${intervalHours}h.` : "Auto-Monitor paused.");
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Schedule update failed");
    } finally {
      setSavingSchedule(false);
    }
  };

  const handleTriggerAutomation = async () => {
    setTriggeringAuto(true);
    try {
      const res = await api.triggerAutomationNow(account.account_id, token);
      await onRefresh();
      notify("success", res.summary);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Automation trigger failed");
    } finally {
      setTriggeringAuto(false);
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
      notify("success", `Dispatched ${res.dispatched} webhook(s).`);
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
      {/* Top Workspace Header + Instant Deliverable Bar */}
      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 sm:p-5 space-y-4">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3">
            <button
              onClick={onBack}
              className="mt-0.5 rounded-xl border border-[var(--border-subtle)] p-2 text-[var(--text-muted)] transition hover:border-emerald-500 hover:text-emerald-500"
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
                Objective: {account.objective} · Incumbent:{" "}
                <strong className="text-[var(--text-secondary)]">{account.incumbent_competitor}</strong>
              </p>
            </div>
          </div>

          {/* Engine & Run Controls */}
          <div className="flex flex-wrap items-center gap-2">
            {runs.length > 0 && (
              <select
                value={activeRun?.run_id || ""}
                onChange={(e) => setSelectedRunId(e.target.value)}
                className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-2 text-xs font-medium"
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
            >
              <option value="free_python">Free Python (Rp 0)</option>
              <option value="live_byok">Live BYOK AI (Full LLM)</option>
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
              onClick={handleRunAgent}
              disabled={runningAgent}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600 disabled:opacity-60"
            >
              {runningAgent ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              Re-Run AI Agent
            </button>
          </div>
        </div>

        {/* Instant Consulting Deliverables Strip */}
        {activeRun && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/5 px-4 py-2.5">
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <span className="font-semibold text-emerald-500">Executive Deliverables Ready (v{activeRun.version}):</span>
              <span className="text-[var(--text-secondary)]">
                3-Yr Value <strong>{formatMoney(activeRun.total_opportunity_idr, activeRun.currency)}</strong> · Payback{" "}
                <strong>~{activeRun.payback_months ?? 14} bln</strong> · Readiness <strong>{activeRun.readiness_score}/100</strong>
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={() => handleExport("pdf")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F172A] px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <FileText className="h-3.5 w-3.5 text-emerald-400" />
                Account Plan (.pdf)
              </button>
              <button
                onClick={() => handleExport("pptx")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-600"
              >
                <Presentation className="h-3.5 w-3.5" />
                Pitch Deck (.pptx)
              </button>
              <button
                onClick={() => handleExport("calendar-ics")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-semibold hover:border-emerald-500 hover:text-emerald-500"
              >
                <CalendarPlus className="h-3.5 w-3.5" />
                Discovery Invite (.ics)
              </button>
            </div>
          </div>
        )}

        {/* 6 Horizontal Animated Pill Tabs */}
        <div className="flex flex-wrap gap-1.5 border-t border-[var(--border-subtle)] pt-3">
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
                    <span className={`rounded-full px-1.5 text-[10px] ${active ? "bg-white/20" : "bg-[var(--bg-subtle)]"}`}>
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
      {/* TAB 1: FULL ENTERPRISE ACCOUNT PLAN (PROFILE, SWOT, MEDDPICC, MAP)    */}
      {/* ===================================================================== */}
      {activeTab === "strategy" && (
        <div className="space-y-5">
          {!activeRun ? (
            <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] py-12 text-center text-xs text-[var(--text-muted)]">
              Click <strong>Re-Run AI Agent</strong> to generate the Strategic Account Plan &amp; Pitching Deck.
            </div>
          ) : (
            <>
              {/* Executive Account Thesis + Business Profile */}
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-500">
                    <Sparkles className="h-4 w-4" /> Executive Account Thesis ({activeRun.llm_provider_used})
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="rounded-lg bg-emerald-500/15 px-3 py-1 font-bold text-emerald-500">
                      3-Yr Value: {formatMoney(activeRun.total_opportunity_idr, activeRun.currency)}
                    </span>
                    <span className="rounded-lg bg-rose-500/15 px-3 py-1 font-bold text-rose-400">
                      Cost of Inaction: {formatMoney(activeRun.cost_of_inaction_idr, activeRun.currency)}
                    </span>
                    <span className="rounded-lg bg-blue-500/15 px-3 py-1 font-bold text-blue-400">
                      Payback: ~{activeRun.payback_months ?? 14} bln
                    </span>
                  </div>
                </div>
                <p className="text-sm leading-relaxed text-[var(--text-secondary)]">{activeRun.executive_summary}</p>

                {activeRun.company_profile && (
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-3 border-t border-[var(--border-subtle)] pt-4 text-xs">
                    <div className="rounded-xl bg-[var(--bg-app)] p-3.5">
                      <div className="text-[10px] font-bold uppercase text-emerald-500 mb-1">Business Footprint</div>
                      <p className="text-[var(--text-secondary)]">{activeRun.company_profile.business_model}</p>
                    </div>
                    <div className="rounded-xl bg-[var(--bg-app)] p-3.5">
                      <div className="text-[10px] font-bold uppercase text-blue-400 mb-1">Regulatory Pressures</div>
                      {activeRun.company_profile.regulatory_context.map((r, i) => (
                        <div key={i} className="mt-1 text-[var(--text-secondary)]">• {r}</div>
                      ))}
                    </div>
                    <div className="rounded-xl bg-[var(--bg-app)] p-3.5">
                      <div className="text-[10px] font-bold uppercase text-amber-500 mb-1">Recommended Entry Wedge</div>
                      <p className="font-medium text-[var(--text-primary)]">{activeRun.company_profile.recommended_wedge}</p>
                    </div>
                  </div>
                )}
              </div>

              {/* Strategic SWOT 2x2 Matrix */}
              {activeRun.swot && (
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                  <h3 className="text-sm font-semibold mb-3">Strategic Account SWOT Matrix</h3>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
                    <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4">
                      <div className="font-bold uppercase text-emerald-500 mb-1.5">Strengths (Our Advantage)</div>
                      {activeRun.swot.strengths.map((s, i) => (
                        <div key={i} className="mt-1 text-[var(--text-secondary)]">• {s}</div>
                      ))}
                    </div>
                    <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4">
                      <div className="font-bold uppercase text-amber-500 mb-1.5">Weaknesses (Gaps to Close)</div>
                      {activeRun.swot.weaknesses.map((w, i) => (
                        <div key={i} className="mt-1 text-[var(--text-secondary)]">• {w}</div>
                      ))}
                    </div>
                    <div className="rounded-xl border border-blue-500/30 bg-blue-500/5 p-4">
                      <div className="font-bold uppercase text-blue-400 mb-1.5">Opportunities (Buying Triggers)</div>
                      {activeRun.swot.opportunities.map((o, i) => (
                        <div key={i} className="mt-1 text-[var(--text-secondary)]">• {o}</div>
                      ))}
                    </div>
                    <div className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-4">
                      <div className="font-bold uppercase text-rose-400 mb-1.5">Threats (Competitive Risks)</div>
                      {activeRun.swot.threats.map((t, i) => (
                        <div key={i} className="mt-1 text-[var(--text-secondary)]">• {t}</div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* White-Space Multi-Treatment Matrix + Bar Chart */}
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="lg:col-span-7 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                  <h3 className="text-sm font-semibold mb-3">Multi-Treatment Solution Sizing (Transparent Unit Economics)</h3>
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
                    3-Year Opportunity Mix ({activeRun.currency === "IDR" ? "Miliar IDR" : "K USD"})
                  </h3>
                  <p className="text-xs text-[var(--text-muted)] mb-4">Commercial breakdown across proposed treatments</p>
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

              {/* 30-60-90 Day Mutual Action Plan */}
              {activeRun.mutual_action_plan && activeRun.mutual_action_plan.length > 0 && (
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                  <h3 className="text-sm font-semibold mb-3">30-60-90 Day Mutual Action Plan (Joint Execution Roadmap)</h3>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
                    {activeRun.mutual_action_plan.map((m, i) => (
                      <div key={i} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 font-bold text-emerald-500">{m.phase}</span>
                          <span className="text-[10px] text-[var(--text-muted)]">{m.owner}</span>
                        </div>
                        <div className="font-semibold text-sm">{m.milestone}</div>
                        <p className="text-[var(--text-secondary)]">{m.deliverable}</p>
                        <div className="rounded-lg bg-blue-500/10 p-2 text-[11px] font-medium text-blue-400">
                          KPI: {m.success_kpi}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* MEDDPICC 8-Dimension Matrix */}
              {activeRun.meddpicc && (
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h3 className="text-sm font-semibold">MEDDPICC Enterprise Qualification Scorecard</h3>
                      <p className="text-xs text-[var(--text-muted)]">
                        Tier: <strong className="text-emerald-500">{activeRun.meddpicc.qualification_tier}</strong>
                      </p>
                    </div>
                    <div className="text-xl font-bold text-emerald-500">{activeRun.meddpicc.overall_score}/100</div>
                  </div>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
                    {activeRun.meddpicc.dimensions.map((d) => (
                      <div key={d.key} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5">
                        <div className="flex items-center justify-between text-xs font-semibold">
                          <span>{d.label}</span>
                          <span className={d.score >= 80 ? "text-emerald-500" : d.score >= 62 ? "text-amber-500" : "text-rose-500"}>
                            {d.score}%
                          </span>
                        </div>
                        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                          <div
                            className={`h-full rounded-full ${d.score >= 80 ? "bg-emerald-500" : d.score >= 62 ? "bg-amber-500" : "bg-rose-500"}`}
                            style={{ width: `${d.score}%` }}
                          />
                        </div>
                        <p className="mt-2 text-[11px] leading-relaxed text-[var(--text-secondary)]">{d.finding}</p>
                        <div className="mt-2 flex flex-wrap items-center gap-1">
                          {d.evidence_refs.map((eid) => (
                            <button
                              key={eid}
                              onClick={() => setInspectedEvidenceId(eid)}
                              className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-500"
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

              {/* Buying Committee + Battlecard */}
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

              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                {activeRun.battlecard && (
                  <div className="lg:col-span-6 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
                    <div className="flex items-center gap-2">
                      <Swords className="h-4 w-4 text-rose-500" />
                      <h3 className="text-sm font-semibold">Incumbent Battlecard vs {activeRun.battlecard.incumbent_name}</h3>
                    </div>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
                      <div className="rounded-xl bg-rose-500/5 border border-rose-500/20 p-3">
                        <div className="font-semibold text-rose-400 mb-1.5">Vulnerabilities</div>
                        {activeRun.battlecard.incumbent_vulnerabilities.map((s, i) => (
                          <div key={i} className="mt-1 text-[var(--text-secondary)]">• {s}</div>
                        ))}
                      </div>
                      <div className="rounded-xl bg-emerald-500/5 border border-emerald-500/20 p-3">
                        <div className="font-semibold text-emerald-500 mb-1.5">Displacement Plays</div>
                        {activeRun.battlecard.displacement_plays.map((p, i) => (
                          <div key={i} className="mt-1 text-[var(--text-secondary)]">▸ {p}</div>
                        ))}
                      </div>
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
                            <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] text-rose-400">{rt.persona}</span>
                            <span className="line-clamp-1">{rt.challenge}</span>
                          </span>
                          {isOpen ? <ChevronUp className="h-4 w-4 shrink-0" /> : <ChevronDown className="h-4 w-4 shrink-0" />}
                        </button>
                        {isOpen && (
                          <div className="border-t border-[var(--border-subtle)] px-4 py-3 space-y-2 text-xs">
                            <p className="text-[var(--text-secondary)]">
                              <strong className="text-emerald-500">Counter:</strong> {rt.counter_argument}
                            </p>
                            <p className="text-[var(--text-secondary)]">
                              <strong className="text-amber-500">Landmine Q:</strong> &ldquo;{rt.landmine_question}&rdquo;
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
      {/* TAB 2: CONSULTING-GRADE 7-SLIDE PITCHING DECK                         */}
      {/* ===================================================================== */}
      {activeTab === "deck" &&
        (activeRun ? (
          <LivePitchDeckPreview
            companyName={account.company_name}
            run={activeRun}
            onDownloadPptx={() => handleExport("pptx")}
            onDownloadPdf={() => handleExport("pdf")}
            onInspectEvidence={(eid) => setInspectedEvidenceId(eid)}
          />
        ) : (
          <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] py-12 text-center text-xs text-[var(--text-muted)]">
            <Presentation className="mx-auto h-8 w-8 mb-2" />
            Run AI Agent to synthesize the 7-Slide Executive Pitching Deck.
          </div>
        ))}

      {/* ===================================================================== */}
      {/* TAB 3: LIVE LANGGRAPH EXECUTION GRAPH & HITL STEERING                 */}
      {/* ===================================================================== */}
      {activeTab === "graph" && (
        <div className="space-y-5">
          {!activeRun ? (
            <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] py-14 text-center">
              <Cpu className="mx-auto h-10 w-10 text-emerald-500" />
              <p className="mt-3 text-sm font-semibold">Click Re-Run AI Agent to execute the LangGraph Multi-Agent pipeline.</p>
            </div>
          ) : (
            <>
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                  <div>
                    <h3 className="text-sm font-semibold">LangGraph Execution Trace — Run v{activeRun.version}</h3>
                    <p className="text-xs text-[var(--text-muted)]">
                      Engine: <span className="font-mono text-emerald-500">{activeRun.llm_provider_used}</span> · Self-Critique Loops:{" "}
                      <strong>{activeRun.revision_count}</strong> · PII Redacted: <strong>{activeRun.pii_redacted_count}</strong>
                    </p>
                  </div>
                  <div className="rounded-xl bg-emerald-500/10 px-3 py-1.5 text-xs font-bold text-emerald-500">
                    Readiness: {activeRun.readiness_score}/100
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
                  {activeRun.node_traces.map((trace, i) => (
                    <motion.button
                      key={`${trace.node_id}-${i}`}
                      whileHover={{ y: -2 }}
                      onClick={() => setSelectedNode(trace)}
                      className={`text-left rounded-2xl border p-4 transition ${
                        selectedNode?.node_id === trace.node_id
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
                                : "bg-indigo-500/15 text-indigo-400"
                          }`}
                        >
                          {trace.status}
                        </span>
                      </div>
                      <div className="mt-2 text-xs font-semibold">{trace.node_name}</div>
                      <p className="mt-1 line-clamp-2 text-[11px] text-[var(--text-muted)]">{trace.summary}</p>
                      <div className="mt-3 flex items-center justify-between text-[10px] text-[var(--text-muted)]">
                        <span>{trace.tools_used.length} tools</span>
                        <span className="font-mono">{trace.duration_ms} ms</span>
                      </div>
                    </motion.button>
                  ))}
                </div>

                {selectedNode && (
                  <div className="mt-4 rounded-xl border border-emerald-500/30 bg-[var(--bg-app)] p-4 text-xs">
                    <div className="font-semibold text-emerald-500">{selectedNode.node_name}</div>
                    <p className="mt-1 text-[var(--text-secondary)]">{selectedNode.summary}</p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {selectedNode.tools_used.map((tool) => (
                        <span key={tool} className="rounded bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[10px]">
                          {tool}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* HITL Gate */}
              <div
                className={`rounded-2xl border p-5 ${
                  activeRun.status === "WAITING_APPROVAL"
                    ? "border-amber-500/50 bg-amber-500/5"
                    : "border-emerald-500/40 bg-emerald-500/5"
                }`}
              >
                <h3 className="text-sm font-semibold">
                  {activeRun.status === "WAITING_APPROVAL"
                    ? "Human-in-the-Loop (HITL) Steering & Sign-Off Gate"
                    : `HITL Status: ${activeRun.status}`}
                </h3>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  {activeRun.status === "WAITING_APPROVAL"
                    ? "Inject insider field intel to regenerate v+1, or Approve to unlock Outreach, Calendar (.ics) & fire Webhooks."
                    : activeRun.reviewer_note}
                </p>

                {activeRun.status === "WAITING_APPROVAL" && (
                  <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
                    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-3">
                      <div className="text-xs font-semibold">Option A · Inject Insider Field Intel &amp; Re-Run (v{activeRun.version + 1})</div>
                      <textarea
                        rows={3}
                        value={hitlIntel}
                        onChange={(e) => setHitlIntel(e.target.value)}
                        placeholder="Contoh: CFO minta 100% OpEx anti-CapEx, kontrak incumbent habis Q3, fokus 60 cabang..."
                        className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 text-xs focus:border-emerald-500 focus:outline-none"
                      />
                      <button
                        onClick={() => handleHitl("revise")}
                        disabled={hitlLoading}
                        className="inline-flex items-center gap-2 rounded-xl border border-indigo-500/40 bg-indigo-500/10 px-4 py-2 text-xs font-semibold text-indigo-400 hover:bg-indigo-500 hover:text-white transition"
                      >
                        {hitlLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                        Inject Intel &amp; Regenerate Plan
                      </button>
                    </div>

                    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-3">
                      <div className="text-xs font-semibold">Option B · Approve Plan &amp; Dispatch Automations</div>
                      <input
                        value={hitlNote}
                        onChange={(e) => setHitlNote(e.target.value)}
                        placeholder="Optional approval note..."
                        className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
                      />
                      <label className="flex cursor-pointer items-center gap-2 text-xs text-[var(--text-secondary)]">
                        <input
                          type="checkbox"
                          checked={dispatchWebhooks}
                          onChange={(e) => setDispatchWebhooks(e.target.checked)}
                          className="h-4 w-4 accent-emerald-500"
                        />
                        Auto-dispatch to {webhooks.filter((w) => w.enabled).length} enabled Webhook(s)
                      </label>
                      <div className="flex gap-2">
                        <button
                          onClick={() => handleHitl("approve")}
                          disabled={hitlLoading}
                          className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600"
                        >
                          {hitlLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                          Approve &amp; Unlock Actions
                        </button>
                        <button
                          onClick={() => handleHitl("reject")}
                          disabled={hitlLoading}
                          className="inline-flex items-center gap-1 rounded-xl border border-rose-500/30 px-3 py-2 text-xs text-rose-500 hover:bg-rose-500/10"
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
      {/* TAB 4: ADDITIONAL OSINT, URLS, & DOCUMENT ENRICHMENT                  */}
      {/* ===================================================================== */}
      {activeTab === "intake" && (
        <div className="space-y-5">
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Globe className="h-4 w-4 text-emerald-500" /> Extra Web &amp; News OSINT Search
              </div>
              <div className="flex gap-2">
                <input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="flex-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
                />
                <button
                  onClick={handleWebSearch}
                  disabled={searchingWeb}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-white"
                >
                  {searchingWeb ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radar className="h-3.5 w-3.5" />}
                  Harvest
                </button>
              </div>
            </div>

            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Link2 className="h-4 w-4 text-blue-500" /> Scrape Specific URLs
              </div>
              <div className="flex gap-2">
                <input
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  placeholder="https://company.co.id/investor-relations"
                  className="flex-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
                />
                <button
                  onClick={handleScrapeUrls}
                  disabled={scrapingUrl}
                  className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3.5 py-2 text-xs font-semibold hover:border-emerald-500"
                >
                  {scrapingUrl ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Scrape"}
                </button>
              </div>
            </div>

            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Upload className="h-4 w-4 text-indigo-500" /> Upload Annual Report / PDF / Excel
              </div>
              <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-app)] px-4 py-4 text-xs hover:border-emerald-500">
                {uploadingFile ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                Drop or click to upload PDF / DOCX / XLSX / CSV
                <input type="file" multiple accept=".pdf,.docx,.xlsx,.csv,.txt,.md" onChange={handleFileUpload} className="hidden" />
              </label>
            </div>

            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <FileText className="h-4 w-4 text-amber-500" /> Add Field Intel / Meeting Notes
                </div>
                <input
                  value={pasteTitle}
                  onChange={(e) => setPasteTitle(e.target.value)}
                  className="w-40 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2 py-1 text-[11px]"
                />
              </div>
              <div className="flex gap-2">
                <textarea
                  rows={2}
                  value={pasteBody}
                  onChange={(e) => setPasteBody(e.target.value)}
                  placeholder="Paste meeting notes, email thread, or insider context..."
                  className="flex-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
                />
                <button
                  onClick={handlePasteIntel}
                  disabled={pasting}
                  className="self-end rounded-xl bg-[var(--bg-subtle)] px-3.5 py-2 text-xs font-semibold hover:bg-emerald-500 hover:text-white"
                >
                  Add
                </button>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <h3 className="text-sm font-semibold">Verified Evidence Signals ({signals.length})</h3>
              <div className="flex gap-1 text-xs">
                {["ALL", "DELTA", "document", "news_rss", "web_search", "field_intel"].map((f) => (
                  <button
                    key={f}
                    onClick={() => setSignalFilter(f)}
                    className={`rounded-lg px-2.5 py-1 capitalize ${
                      signalFilter === f ? "bg-emerald-500 text-white" : "bg-[var(--bg-app)] text-[var(--text-muted)]"
                    }`}
                  >
                    {f.replace("_", " ")}
                  </button>
                ))}
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {filteredSignals.map((sig) => (
                <div key={sig.signal_id} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex flex-wrap gap-1.5">
                      <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                        {sig.source_badge}
                      </span>
                      <span className="rounded bg-[var(--bg-subtle)] px-2 py-0.5 text-[10px] uppercase">{sig.category}</span>
                      {sig.is_delta && <span className="rounded bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold text-amber-500">DELTA</span>}
                    </div>
                    <button
                      onClick={async () => {
                        await api.deleteSignal(account.account_id, sig.signal_id, token);
                        await onRefresh();
                        notify("info", "Signal deleted.");
                      }}
                      className="text-[var(--text-muted)] hover:text-rose-500"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-2 text-xs font-semibold">{sig.title}</div>
                  <p className="mt-1 text-xs text-[var(--text-secondary)]">{sig.excerpt}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ===================================================================== */}
      {/* TAB 5: ACTIONABLE OUTREACH (MAILTO, WHATSAPP, CALENDAR .ICS)          */}
      {/* ===================================================================== */}
      {activeTab === "outreach" && (
        <div className="space-y-5">
          {!activeRun || !activeRun.outbound_sequence ? (
            <div className="rounded-2xl border border-amber-500/40 bg-amber-500/5 p-8 text-center">
              <Clock className="mx-auto h-8 w-8 text-amber-500" />
              <h3 className="mt-3 text-sm font-semibold">Approve at HITL Gate to Unlock Instant Outreach &amp; Discovery Playbook</h3>
              <p className="mx-auto mt-1 max-w-md text-xs text-[var(--text-muted)]">
                Approve once so your Executive Email (`mailto:`), WhatsApp Brief (`wa.me`), LinkedIn DM, and C-Level Discovery Playbook unlock safely.
              </p>
              <button
                onClick={() => setActiveTab("graph")}
                className="mt-4 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600"
              >
                Go to HITL Gate (1-Click Approve)
              </button>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                {/* Executive Email + Direct mailto: */}
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold uppercase text-emerald-500">1. Executive Email</span>
                      <div className="flex gap-1.5">
                        <a
                          href={`mailto:?subject=${encodeURIComponent(activeRun.outbound_sequence.executive_email_subject)}&body=${encodeURIComponent(activeRun.outbound_sequence.executive_email_body)}`}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-500 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-600"
                        >
                          <Mail className="h-3 w-3" /> Open Mail
                        </a>
                        <button
                          onClick={() =>
                            copyText(
                              `Subject: ${activeRun.outbound_sequence!.executive_email_subject}\n\n${activeRun.outbound_sequence!.executive_email_body}`,
                              "Email",
                            )
                          }
                          className="rounded-lg border border-[var(--border-subtle)] px-2 py-1 text-[11px]"
                        >
                          <Copy className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                    <div className="mt-2 rounded-lg bg-[var(--bg-app)] px-2.5 py-1.5 text-xs font-semibold">
                      {activeRun.outbound_sequence.executive_email_subject}
                    </div>
                    <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-[var(--text-secondary)]">
                      {activeRun.outbound_sequence.executive_email_body}
                    </pre>
                  </div>
                </div>

                {/* LinkedIn DM + Calendar Invite */}
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold uppercase text-blue-400">2. LinkedIn DM + Calendar</span>
                      <button
                        onClick={() => copyText(activeRun.outbound_sequence!.linkedin_dm, "LinkedIn DM")}
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2 py-1 text-[11px]"
                      >
                        <Copy className="h-3 w-3" /> Copy
                      </button>
                    </div>
                    <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                      {activeRun.outbound_sequence.linkedin_dm}
                    </p>
                  </div>
                  <button
                    onClick={() => handleExport("calendar-ics")}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs font-semibold text-emerald-500 hover:bg-emerald-500 hover:text-white transition"
                  >
                    <CalendarPlus className="h-4 w-4" /> Download Outlook / Google Calendar Invite (.ics)
                  </button>
                </div>

                {/* WhatsApp Executive Brief + Direct wa.me */}
                <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold uppercase text-emerald-400">3. WhatsApp Brief</span>
                      <div className="flex gap-1.5">
                        <a
                          href={`https://wa.me/?text=${encodeURIComponent(activeRun.outbound_sequence.whatsapp_brief)}`}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700"
                        >
                          <MessageCircle className="h-3 w-3" /> Send WA
                        </a>
                        <button
                          onClick={() => copyText(activeRun.outbound_sequence!.whatsapp_brief, "WhatsApp Brief")}
                          className="rounded-lg border border-[var(--border-subtle)] px-2 py-1 text-[11px]"
                        >
                          <Copy className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                    <pre className="mt-3 whitespace-pre-wrap font-sans text-xs leading-relaxed text-[var(--text-secondary)]">
                      {activeRun.outbound_sequence.whatsapp_brief}
                    </pre>
                  </div>
                </div>
              </div>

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
                      <div className="text-[var(--text-secondary)]"><strong>Hook:</strong> {item.opening_hook}</div>
                      <div>
                        {item.must_ask_questions.map((q, qi) => (
                          <div key={qi} className="mt-1 text-[var(--text-secondary)]">• {q}</div>
                        ))}
                      </div>
                      {item.landmine_to_drop && (
                        <div className="rounded-lg bg-amber-500/10 p-2 text-[11px] text-amber-400">
                          <strong>Landmine:</strong> {item.landmine_to_drop}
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
      {/* TAB 6: REAL AUTOMATION SCHEDULER, HANDOFF, WEBHOOKS & AUDIT TRAIL     */}
      {/* ===================================================================== */}
      {activeTab === "automation" && (
        <div className="space-y-5">
          {/* Per-Account Autonomous Watchlist Scheduler */}
          <div className="rounded-2xl border border-emerald-500/40 bg-[var(--bg-surface)] p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-emerald-500" />
                <h3 className="text-sm font-semibold">Autonomous Background Watchlist &amp; Alert Trigger</h3>
              </div>
              <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-500">
                {watchRule?.runs_executed ?? 0} autonomous run(s) completed
              </span>
            </div>
            <p className="text-xs text-[var(--text-muted)]">
              Backend scheduler otomatis menarik berita/sinyal baru untuk <strong>{account.company_name}</strong> sesuai jadwal, menandai delta alert, dan otomatis menembak webhook ke Slack/Teams/Discord/n8n/CRM jika ditemukan pemicu baru.
            </p>
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <select
                value={intervalHours}
                onChange={(e) => setIntervalHours(Number(e.target.value))}
                className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2"
              >
                <option value={6}>Every 6 Hours</option>
                <option value={24}>Daily (Every 24 Hours)</option>
                <option value={168}>Weekly (Every 7 Days)</option>
                <option value={0}>Paused (Manual Only)</option>
              </select>
              <label className="inline-flex items-center gap-2 text-[var(--text-secondary)]">
                <input
                  type="checkbox"
                  checked={autoWebhookDelta}
                  onChange={(e) => setAutoWebhookDelta(e.target.checked)}
                  className="h-4 w-4 accent-emerald-500"
                />
                Auto-fire Webhook Alert on Delta Signal
              </label>
              <button
                onClick={handleSaveSchedule}
                disabled={savingSchedule}
                className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3.5 py-2 font-semibold hover:border-emerald-500"
              >
                {savingSchedule ? "Saving..." : "Save Schedule"}
              </button>
              <button
                onClick={handleTriggerAutomation}
                disabled={triggeringAuto}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-4 py-2 font-semibold text-white hover:bg-emerald-600"
              >
                {triggeringAuto ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radar className="h-3.5 w-3.5" />}
                Run Automation Pipeline Now
              </button>
            </div>
            {watchRule && (
              <div className="rounded-xl bg-[var(--bg-app)] px-3.5 py-2 text-[11px] text-[var(--text-secondary)]">
                Last Status: <strong>{watchRule.last_result_summary}</strong>
                {watchRule.next_run_at && ` · Next Auto-Scan: ${new Date(watchRule.next_run_at).toLocaleString()}`}
              </div>
            )}
          </div>

          {activeRun && (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
              <div className="lg:col-span-6 rounded-2xl border border-emerald-500/30 bg-emerald-500/5 p-5 space-y-3">
                <div className="flex items-center gap-2 text-sm font-semibold text-emerald-500">
                  <ArrowRightLeft className="h-4 w-4" /> Ecosystem Bridge → App #1 (Enterprise RFP Architect)
                </div>
                <p className="text-xs text-[var(--text-secondary)]">
                  Begitu klien mengundang tender/KAK/TOR, klik tombol ini untuk langsung mengirim Account Plan, Buying Committee, &amp; estimasi nilai ke tabel Supabase `public.rfp_projects` App #1.
                </p>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={handleHandoff}
                    disabled={handoffLoading}
                    className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600"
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
                  <pre className="max-h-36 overflow-auto rounded-xl bg-[var(--bg-surface)] p-3 font-mono text-[10px]">
                    {JSON.stringify(handoffResult, null, 2)}
                  </pre>
                )}
              </div>

              <div className="lg:col-span-6 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 space-y-3">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Download className="h-4 w-4 text-emerald-500" /> Export &amp; Webhook Dispatch (Run v{activeRun.version})
                </div>
                <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 text-left">
                  <button onClick={() => handleExport("pdf")} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 hover:border-emerald-500">
                    <div className="text-xs font-semibold">Account Plan</div>
                    <div className="text-[10px] text-[var(--text-muted)]">5-Page PDF</div>
                  </button>
                  <button onClick={() => handleExport("pptx")} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 hover:border-emerald-500">
                    <div className="text-xs font-semibold">Pitch Deck</div>
                    <div className="text-[10px] text-[var(--text-muted)]">7-Slide PPTX</div>
                  </button>
                  <button onClick={() => handleExport("calendar-ics")} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 hover:border-emerald-500">
                    <div className="text-xs font-semibold">Calendar</div>
                    <div className="text-[10px] text-[var(--text-muted)]">Invite .ics</div>
                  </button>
                  <button onClick={() => handleExport("markdown")} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 hover:border-emerald-500">
                    <div className="text-xs font-semibold">Markdown</div>
                    <div className="text-[10px] text-[var(--text-muted)]">Wiki .md</div>
                  </button>
                </div>
                <button
                  onClick={handleManualDispatch}
                  disabled={dispatchingManual}
                  className="inline-flex items-center gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3.5 py-2 text-xs font-semibold hover:border-emerald-500"
                >
                  {dispatchingManual ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Webhook className="h-3.5 w-3.5" />}
                  Dispatch to Enabled Webhooks (Slack / Teams / Discord / n8n / CRM)
                </button>
              </div>
            </div>
          )}

          {/* Webhook Delivery Logs */}
          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
            <h3 className="text-sm font-semibold mb-3">Webhook Delivery Trace</h3>
            {!activeRun || activeRun.webhook_deliveries.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">No webhook deliveries recorded yet for this run.</p>
            ) : (
              <div className="space-y-2.5">
                {activeRun.webhook_deliveries.map((d) => (
                  <div key={d.delivery_id} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-emerald-500">{d.channel}</span>
                        <span className="font-semibold">{d.webhook_name}</span>
                        <span className="rounded bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[10px]">HTTP {d.http_status} · {d.status}</span>
                      </div>
                      <span className="font-mono text-[11px] text-[var(--text-muted)]">{d.latency_ms} ms</span>
                    </div>
                    <p className="mt-1 text-[11px] text-[var(--text-secondary)]">{d.response_message}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
            <div className="flex items-center gap-2 mb-3">
              <Activity className="h-4 w-4 text-emerald-500" />
              <h3 className="text-sm font-semibold">Immutable Account Audit Trail ({auditLogs.length})</h3>
            </div>
            <div className="max-h-64 overflow-y-auto divide-y divide-[var(--border-subtle)] text-xs">
              {auditLogs.map((log) => (
                <div key={log.log_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-500">{log.action}</span>
                    <span className="text-[var(--text-secondary)]">{log.detail}</span>
                  </div>
                  <span className="text-[11px] text-[var(--text-muted)]">{log.actor} · {new Date(log.timestamp).toLocaleTimeString()}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Evidence Citation Drawer */}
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
                <button onClick={() => setInspectedEvidenceId(null)} className="rounded-lg p-1 text-[var(--text-muted)]">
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
