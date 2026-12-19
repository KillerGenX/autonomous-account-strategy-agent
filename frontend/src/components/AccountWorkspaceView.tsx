"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  Download,
  Calendar,
  Check,
  RefreshCw,
  Loader2,
  SlidersHorizontal,
  Search,
  Globe,
  Upload,
  StickyNote,
  Trash2,
  Mail,
  MessageSquare,
  Copy,
  Send,
  Radar,
  ArrowUpRight,
  ChevronDown,
  ChevronUp,
  RotateCcw,
  Plus,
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
  AgentRunState,
  AudienceMode,
  AuditLogEntry,
  CurrencyCode,
  ExecutionMode,
  OutputLanguage,
  SignalItem,
  SuiteSyncData,
  WatchRule,
  WebhookConfig,
} from "@/lib/types";
import { api, companyMonogram, downloadFile, formatMoney, type StreamProgressEvent } from "@/lib/api";
import LivePitchDeckPreview from "./LivePitchDeckPreview";

interface AccountWorkspaceViewProps {
  account: AccountRecord;
  signals: SignalItem[];
  runs: AgentRunState[];
  auditLogs: AuditLogEntry[];
  watchRule: WatchRule | null;
  webhooks: WebhookConfig[];
  catalogSkus?: SuiteSyncData["rate_card"];
  token: string | null;
  isDemo?: boolean;
  hasByokKey?: boolean;
  activeModelLabel?: string;
  onOpenVault?: () => void;
  onBack: () => void;
  onRefresh: () => Promise<void>;
  notify: (type: "success" | "error" | "info", msg: string) => void;
}

type WorkspaceTab = "overview" | "pitch" | "people" | "sources";
type PlaybookTab = "plan" | "swot" | "score";

interface BuilderRow {
  uid: string;
  treatment: string;
  solution_name: string;
  matched_sku: string;
  pricing_source: "catalog" | "ai_estimate";
  billing_model: string;
  unit_count: number;
  unit_label: string;
  otcM: number;
  mrcM: number;
  phase: string;
  rationale: string;
  sizing_assumption: string;
}

const BAR_COLORS = ["#10B981", "#2563EB", "#4F46E5", "#F59E0B", "#0D9488", "#E11D48"];
const TREATMENT_OPTIONS = ["Connectivity", "Cloud & DC", "ICT Service", "License Software", "Hardware / CPE"];
const BILLING_OPTIONS = ["OTC+MRC", "MRC (OpEx)", "ARC", "One-Time"];
const DURATION_PRESETS = [
  { label: "1 Yr", months: 12 },
  { label: "2 Yr", months: 24 },
  { label: "3 Yr", months: 36 },
  { label: "4 Yr", months: 48 },
  { label: "5 Yr", months: 60 },
];
const RUN_STREAM_STEPS: Array<{ id: string; label: string }> = [
  { id: "intake", label: "Sources" },
  { id: "harvester", label: "Agent 1 · KYC" },
  { id: "strategist", label: "Agent 2 · Strategy" },
  { id: "redteam", label: "Agent 3 · Red-Team" },
  { id: "deck", label: "Agent 4 · Deck" },
];

function buildInitialRows(run: AgentRunState | null): BuilderRow[] {
  if (!run) return [];
  return (run.whitespace_opportunities || []).map((o, idx) => ({
    uid: `${run.run_id}-${idx}-${o.matched_sku || "sku"}`,
    treatment: o.treatment || "ICT Service",
    solution_name: o.solution_name || "Enterprise Solution",
    matched_sku: o.matched_sku || `SKU-${idx + 1}`,
    pricing_source: o.pricing_source === "catalog" ? "catalog" : "ai_estimate",
    billing_model: o.billing_model || "OTC+MRC",
    unit_count: o.unit_count && o.unit_count > 0 ? o.unit_count : 1,
    unit_label: o.unit_label || "Unit",
    otcM: Math.round(((o.unit_otc_idr || 0) / 1_000_000) * 10) / 10,
    mrcM: Math.round(((o.unit_monthly_idr || 0) / 1_000_000) * 10) / 10,
    phase: o.phase || "Core Scale (3-12m)",
    rationale: o.rationale || "",
    sizing_assumption: o.sizing_assumption || "",
  }));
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

function riskPill(risk?: string): { bg: string; fg: string; label: string } {
  if (risk === "Low Risk") return { bg: "var(--status-ok-bg)", fg: "var(--status-ok)", label: "Low risk" };
  if (risk === "Moderate Risk") return { bg: "var(--status-warn-bg)", fg: "var(--status-warn)", label: "Moderate risk" };
  if (risk === "High Scrutiny") return { bg: "var(--status-danger-bg)", fg: "var(--status-danger)", label: "High scrutiny" };
  return { bg: "var(--bg-subtle)", fg: "var(--text-muted)", label: "Unverified" };
}

function scoreColor(score: number): string {
  if (score >= 80) return "#10B981";
  if (score >= 62) return "#F59E0B";
  return "#E11D48";
}

export default function AccountWorkspaceView({
  account,
  signals,
  runs,
  auditLogs,
  watchRule,
  webhooks,
  catalogSkus = [],
  token,
  isDemo = false,
  hasByokKey = false,
  activeModelLabel,
  onOpenVault,
  onBack,
  onRefresh,
  notify,
}: AccountWorkspaceViewProps) {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("overview");
  const [playbookTab, setPlaybookTab] = useState<PlaybookTab>("plan");
  const [selectedRunId, setSelectedRunId] = useState<string>(runs[0]?.run_id || "");
  const [audience, setAudience] = useState<AudienceMode>("client");
  const [showFullBrief, setShowFullBrief] = useState(false);
  const [showKycMore, setShowKycMore] = useState(false);

  // Supabase logged-in users ALWAYS run 100% Pure Live AI (no Free Python mode!)
  const execMode: ExecutionMode = isDemo ? "free_python" : "live_byok";
  const [lang, setLang] = useState<OutputLanguage>(account.output_language || "id");
  const [currency, setCurrency] = useState<CurrencyCode>(account.currency || "IDR");
  const [runningAgent, setRunningAgent] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [runElapsed, setRunElapsed] = useState(0);
  const [runStepStates, setRunStepStates] = useState<Record<string, "running" | "done">>({});
  const [runLiveLogs, setRunLiveLogs] = useState<Array<{ msg: string; detail?: string; sec?: number }>>([]);
  const [approving, setApproving] = useState(false);

  const [fieldIntel, setFieldIntel] = useState("");
  const [revising, setRevising] = useState(false);

  const [contractMonths, setContractMonths] = useState<number>(36);
  const [builderRows, setBuilderRows] = useState<BuilderRow[]>([]);
  const [builderDirty, setBuilderDirty] = useState(false);
  const [catalogPickerOpen, setCatalogPickerOpen] = useState(false);
  const [savingSizing, setSavingSizing] = useState(false);

  const [openPersonaIdx, setOpenPersonaIdx] = useState<number | null>(null);
  const [openCritiqueId, setOpenCritiqueId] = useState<string | null>("RT-01");

  const [intakeMode, setIntakeMode] = useState<"search" | "url" | "upload" | "paste">("search");
  const [searchQuery, setSearchQuery] = useState("");
  const [urlInput, setUrlInput] = useState("");
  const [pasteBody, setPasteBody] = useState("");
  const [ingesting, setIngesting] = useState(false);
  const uploadInputRef = useRef<HTMLInputElement>(null);

  const [watchInterval, setWatchInterval] = useState<number>(watchRule?.interval_hours ?? 24);
  const [triggeringWatch, setTriggeringWatch] = useState(false);
  const [dispatchingHooks, setDispatchingHooks] = useState(false);
  const [handingOff, setHandingOff] = useState(false);

  useEffect(() => {
    if (runs.length > 0 && !runs.some((r) => r.run_id === selectedRunId)) {
      setSelectedRunId(runs[0].run_id);
    }
  }, [runs, selectedRunId]);

  const activeRun = useMemo(
    () => runs.find((r) => r.run_id === selectedRunId) || runs[0] || null,
    [runs, selectedRunId],
  );

  useEffect(() => {
    const initialMonths = activeRun?.whitespace_opportunities?.[0]?.contract_months || 36;
    setContractMonths(initialMonths);
    setBuilderRows(buildInitialRows(activeRun));
    setBuilderDirty(false);
    setCatalogPickerOpen(false);
  }, [activeRun?.run_id, activeRun?.updated_at]);

  useEffect(() => {
    if (!runningAgent) return;
    const t0 = Date.now();
    const timer = setInterval(() => {
      setRunElapsed(Math.round((Date.now() - t0) / 100) / 10);
    }, 500);
    return () => clearInterval(timer);
  }, [runningAgent]);

  useEffect(() => {
    if (watchRule) setWatchInterval(watchRule.interval_hours);
  }, [watchRule]);

  const sizingPreview = useMemo(() => {
    if (!activeRun) return null;
    const coiRatio =
      activeRun.total_opportunity_idr > 0
        ? activeRun.cost_of_inaction_idr / activeRun.total_opportunity_idr
        : 0.36;
    const effMonths = Math.max(1, Math.min(120, Math.round(contractMonths || 36)));

    const rows = builderRows.map((row, idx) => {
      const units = Math.max(0.5, Number(row.unit_count) || 1);
      const effOtcIdr = Math.max(0, (Number(row.otcM) || 0) * 1_000_000);
      const isOneTime = row.billing_model.toLowerCase().includes("one-time");
      const effMrcIdr = isOneTime ? 0 : Math.max(0, (Number(row.mrcM) || 0) * 1_000_000);
      const rowOtcTotal = effOtcIdr * units;
      const rowMrcTotal = effMrcIdr * units;
      const previewIdr = Math.max(
        1_000_000,
        Math.round((rowOtcTotal + rowMrcTotal * effMonths) / 1_000_000) * 1_000_000,
      );
      return {
        ...row,
        idx,
        units,
        effOtcIdr,
        effMrcIdr,
        rowOtcTotal,
        rowMrcTotal,
        previewIdr,
      };
    });

    const totalOtcIdr = rows.reduce((acc, r) => acc + r.rowOtcTotal, 0);
    const totalMrcIdr = rows.reduce((acc, r) => acc + r.rowMrcTotal, 0);
    const totalIdr = rows.reduce((acc, r) => acc + r.previewIdr, 0);
    const coiIdr = Math.round((totalIdr * coiRatio) / 1_000_000) * 1_000_000;
    const durationLabel = effMonths % 12 === 0 ? `${effMonths / 12}-year` : `${effMonths}-month`;
    const durationShortId = effMonths % 12 === 0 ? `${effMonths / 12} Tahun` : `${effMonths} Bln`;
    const chartData = rows.map((r, idx) => ({
      name:
        r.solution_name.trim().split(/\s+/).slice(0, 2).join(" ") ||
        r.treatment.split(" ")[0] ||
        `Item ${idx + 1}`,
      fullName: r.solution_name || r.treatment,
      value:
        activeRun.currency === "IDR"
          ? Number((r.previewIdr / 1_000_000_000).toFixed(2))
          : Number((r.previewIdr / 16_000 / 1_000).toFixed(1)),
    }));
    return {
      rows,
      effMonths,
      durationLabel,
      durationShortId,
      totalOtcIdr,
      totalMrcIdr,
      totalIdr,
      coiIdr,
      dirty: builderDirty,
      chartData,
    };
  }, [activeRun, builderRows, contractMonths, builderDirty]);

  const updateBuilderRow = (uid: string, patch: Partial<BuilderRow>) => {
    setBuilderRows((prev) => prev.map((r) => (r.uid === uid ? { ...r, ...patch } : r)));
    setBuilderDirty(true);
  };

  const removeBuilderRow = (uid: string) => {
    setBuilderRows((prev) => {
      if (prev.length <= 1) return prev;
      return prev.filter((r) => r.uid !== uid);
    });
    setBuilderDirty(true);
  };

  const addCatalogSkuToBuilder = (sku: SuiteSyncData["rate_card"][number]) => {
    const newRow: BuilderRow = {
      uid: `cat-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      treatment: TREATMENT_OPTIONS.includes(sku.treatment) ? sku.treatment : "ICT Service",
      solution_name: sku.name,
      matched_sku: sku.service_id,
      pricing_source: "catalog",
      billing_model: BILLING_OPTIONS.includes(sku.billing_model) ? sku.billing_model : "OTC+MRC",
      unit_count: 1,
      unit_label: sku.uom || "Unit",
      otcM: Math.round(((sku.otc_idr || 0) / 1_000_000) * 10) / 10,
      mrcM: Math.round(((sku.mrc_idr || 0) / 1_000_000) * 10) / 10,
      phase: "Core Scale (3-12m)",
      rationale: sku.notes || "Ditambahkan dari Katalog Produk & Pricing perusahaan.",
      sizing_assumption: `Dari Katalog (${sku.service_id}) · ${sku.uom || "Unit"}`,
    };
    setBuilderRows((prev) => [...prev, newRow]);
    setCatalogPickerOpen(false);
    setBuilderDirty(true);
  };

  const addCustomRowToBuilder = () => {
    const idx = builderRows.length + 1;
    const newRow: BuilderRow = {
      uid: `custom-${Date.now()}-${idx}`,
      treatment: "ICT Service",
      solution_name: `Custom Solution #${idx}`,
      matched_sku: `CUSTOM-0${idx}`,
      pricing_source: "ai_estimate",
      billing_model: "OTC+MRC",
      unit_count: 1,
      unit_label: "Paket",
      otcM: 50,
      mrcM: 15,
      phase: "Core Scale (3-12m)",
      rationale: "Custom commercial item ditambahkan langsung oleh Solution Architect.",
      sizing_assumption: "Custom item — sesuaikan Qty, OTC, dan MRC sesuai skenario klien",
    };
    setBuilderRows((prev) => [...prev, newRow]);
    setBuilderDirty(true);
  };

  const handleRunAgent = async () => {
    setRunningAgent(true);
    setRunError(null);
    setRunElapsed(0);
    setRunStepStates({ intake: "running" });
    setRunLiveLogs([{ msg: `Memulai analisis live untuk ${account.company_name}...`, sec: 0 }]);
    try {
      const res = await api.runAgentStream(
        account.account_id,
        { execution_mode: execMode, output_language: lang, currency, auto_osint: signals.length === 0 },
        token,
        (evt: StreamProgressEvent) => {
          if (evt.elapsed_s !== undefined) setRunElapsed(evt.elapsed_s);
          if (evt.type === "progress" && evt.step) {
            const normStep = evt.step === "strategist_rev" ? "strategist" : evt.step;
            setRunStepStates((prev) => ({
              ...prev,
              [normStep]: evt.status === "done" ? "done" : "running",
            }));
            if (evt.message) {
              setRunLiveLogs((prev) => [
                ...prev.slice(-6),
                { msg: evt.message || "", detail: evt.detail, sec: evt.elapsed_s },
              ]);
            }
          }
        },
      );
      await onRefresh();
      setSelectedRunId(res.run.run_id);
      notify("success", `Run v${res.run.version} ready via ${res.run.llm_provider_used} (${res.run.readiness_score}/100).`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Run failed";
      setRunError(msg);
      notify("error", msg);
    } finally {
      setRunningAgent(false);
    }
  };

  const handleSaveDealBuilder = async () => {
    if (!activeRun || !sizingPreview || builderRows.length === 0) return;
    setSavingSizing(true);
    try {
      await api.saveDealBuilder(
        account.account_id,
        activeRun.run_id,
        {
          contract_months: sizingPreview.effMonths,
          items: sizingPreview.rows.map((r) => ({
            treatment: r.treatment,
            solution_name: r.solution_name.trim() || r.treatment,
            matched_sku: r.matched_sku.trim() || "CUSTOM",
            pricing_source: r.pricing_source,
            billing_model: r.billing_model,
            unit_count: r.units,
            unit_label: r.unit_label.trim() || "Unit",
            unit_otc_idr: r.effOtcIdr,
            unit_monthly_idr: r.effMrcIdr,
            phase: r.phase || "Core Scale (3-12m)",
            rationale: r.rationale || "",
            sizing_assumption: r.sizing_assumption || "",
          })),
        },
        token,
      );
      await onRefresh();
      setBuilderDirty(false);
      notify("success", `Commercial deal (${sizingPreview.durationShortId}, ${builderRows.length} item) tersimpan ke slides, PDF, & AI Memory.`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Save failed");
    } finally {
      setSavingSizing(false);
    }
  };

  const handleApproveRun = async () => {
    if (!activeRun) return;
    setApproving(true);
    try {
      const res = await api.hitlDecision(
        account.account_id,
        activeRun.run_id,
        { decision: "approve", reviewer_note: "Approved", dispatch_webhooks: true },
        token,
      );
      await onRefresh();
      notify("success", `Approved. Outreach unlocked (${res.webhooks_dispatched ?? 0} webhooks sent).`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Approval failed");
    } finally {
      setApproving(false);
    }
  };

  const handleSteerRevise = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeRun || !fieldIntel.trim()) return;
    setRevising(true);
    try {
      const res = await api.hitlDecision(
        account.account_id,
        activeRun.run_id,
        { decision: "revise", field_intel_injection: fieldIntel.trim() },
        token,
      );
      setFieldIntel("");
      await onRefresh();
      setSelectedRunId(res.run.run_id);
      notify("success", `Updated to v${res.run.version}.`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Update failed");
    } finally {
      setRevising(false);
    }
  };

  const handleExportPdf = async () => {
    if (!activeRun) return;
    try {
      const safe = account.company_name.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 36);
      await downloadFile(
        `/api/v1/accounts/${account.account_id}/runs/${activeRun.run_id}/export/pdf?audience=${audience}`,
        `AccountPlan_${safe}_${audience}_v${activeRun.version}.pdf`,
        token,
      );
      notify("success", "Account Plan PDF downloaded.");
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "PDF export failed");
    }
  };

  const handleExportPptx = async () => {
    if (!activeRun) return;
    try {
      const safe = account.company_name.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 36);
      await downloadFile(
        `/api/v1/accounts/${account.account_id}/runs/${activeRun.run_id}/export/pptx?audience=${audience}`,
        `PitchDeck_${safe}_${audience}_v${activeRun.version}.pptx`,
        token,
      );
      notify("success", "Pitch Deck PPTX downloaded.");
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "PPTX export failed");
    }
  };

  const handleExportIcs = async () => {
    if (!activeRun) return;
    try {
      const safe = account.company_name.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 36);
      await downloadFile(
        `/api/v1/accounts/${account.account_id}/runs/${activeRun.run_id}/export/calendar-ics`,
        `Discovery_${safe}.ics`,
        token,
      );
      notify("success", "Calendar invite downloaded.");
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Calendar export failed");
    }
  };

  const handleSignalAction = async (e: React.FormEvent) => {
    e.preventDefault();
    setIngesting(true);
    try {
      if (intakeMode === "search") {
        const res = await api.webSearchSignals(account.account_id, searchQuery.trim(), 6, token);
        notify("success", `Added ${res.new_count} web source(s).`);
        setSearchQuery("");
      } else if (intakeMode === "url") {
        const urls = urlInput
          .split(/[\n,]/)
          .map((u) => u.trim())
          .filter(Boolean);
        if (urls.length === 0) return;
        const res = await api.scrapeUrlSignals(account.account_id, urls, token);
        notify("success", `Scraped ${res.new_count} source(s).`);
        setUrlInput("");
      } else if (intakeMode === "paste") {
        if (pasteBody.trim().length < 10) {
          notify("error", "Enter at least 10 characters.");
          return;
        }
        const res = await api.pasteIntel(account.account_id, "Field Note", pasteBody.trim(), "field_intel", token);
        notify("success", `Saved ${res.new_count} note.`);
        setPasteBody("");
      }
      await onRefresh();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Import failed");
    } finally {
      setIngesting(false);
    }
  };

  const handleFileUpload = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setIngesting(true);
    try {
      const res = await api.uploadFiles(account.account_id, Array.from(fileList), token);
      await onRefresh();
      notify("success", `Added ${res.new_count} excerpt(s) from ${res.files_processed.join(", ")}.`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Upload failed");
    } finally {
      setIngesting(false);
      if (uploadInputRef.current) uploadInputRef.current.value = "";
    }
  };

  const kyc = activeRun?.kyc_profile || null;
  const tone = monogramTone(account.industry);
  const st = statusPill(activeRun?.status || account.latest_run_status);
  const rk = riskPill(kyc?.kyc_credit_risk);
  const currCode: CurrencyCode = activeRun?.currency || account.currency || "IDR";

  const traceMap = useMemo(() => {
    const m: Record<string, { status: string; ms: number }> = {};
    for (const t of activeRun?.node_traces || []) {
      const key = t.node_id.startsWith("redteam")
        ? "redteam"
        : t.node_id.startsWith("strategist")
          ? "strategist"
          : t.node_id;
      m[key] = { status: t.status, ms: t.duration_ms };
    }
    return m;
  }, [activeRun]);

  // Radial Readiness Ring math
  const score = activeRun?.readiness_score ?? 0;
  const rR = 36;
  const rC = 2 * Math.PI * rR;
  const rOff = rC * (1 - score / 100);

  const tabs: Array<{ id: WorkspaceTab; label: string; count?: number }> = [
    { id: "overview", label: "Overview" },
    { id: "pitch", label: "Pitch Deck", count: activeRun?.pitch_slides?.length },
    { id: "people", label: "People & Edge" },
    { id: "sources", label: "Sources & Flow", count: signals.length },
  ];

  return (
    <div className="min-h-[calc(100vh-56px)]">
      {/* Crisp Sticky Workspace Header */}
      <div className="sticky top-14 z-10 flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] bg-[var(--bg-surface)] px-6 py-3">
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={onBack}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[var(--border-hairline)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
          >
            <ArrowLeft className="h-4 w-4" strokeWidth={1.75} />
          </button>
          <div
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg font-mono text-[12px] font-semibold"
            style={{ backgroundColor: tone.bg, color: tone.fg }}
          >
            {companyMonogram(account.company_name)}
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2.5">
              <h1 className="truncate text-[16px] font-semibold tracking-[-0.015em] text-[var(--text-primary)]">
                {account.company_name}
              </h1>
              <span
                className="inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11.5px] font-medium"
                style={{ backgroundColor: st.bg, color: st.fg }}
              >
                <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: st.fg }} />
                {st.label}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[12px] text-[var(--text-muted)]">
              <span className="truncate">{kyc?.legal_entity || account.industry}</span>
              {activeRun && (
                <span
                  className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-mono text-[10.5px] font-medium"
                  style={{
                    backgroundColor: activeRun.llm_provider_used.includes("deterministic")
                      ? "var(--bg-subtle)"
                      : "var(--status-ok-bg)",
                    color: activeRun.llm_provider_used.includes("deterministic")
                      ? "var(--text-muted)"
                      : "var(--status-ok)",
                  }}
                >
                  {activeRun.llm_provider_used}
                </span>
              )}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {runs.length > 0 && (
            <select
              value={activeRun?.run_id || ""}
              onChange={(e) => setSelectedRunId(e.target.value)}
              className="h-8 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2.5 font-mono text-[12px]"
            >
              {runs.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  v{r.version} ({r.readiness_score})
                </option>
              ))}
            </select>
          )}

          {isDemo ? (
            <span className="hidden h-8 items-center rounded-lg bg-[var(--bg-subtle)] px-2.5 font-mono text-[11px] text-[var(--text-muted)] sm:inline-flex">
              Demo
            </span>
          ) : hasByokKey ? (
            <span className="hidden h-8 items-center gap-1.5 rounded-lg bg-[var(--status-ok-bg)] px-2.5 font-mono text-[11px] font-medium text-[var(--status-ok)] sm:inline-flex">
              <span className="h-1.5 w-1.5 rounded-full bg-[var(--status-ok)]" />
              {activeModelLabel || "Live AI"}
            </span>
          ) : (
            <button
              type="button"
              onClick={onOpenVault}
              className="inline-flex h-8 items-center rounded-lg bg-[var(--status-warn-bg)] px-2.5 text-[11.5px] font-medium text-[var(--status-warn)]"
            >
              Add API Key
            </button>
          )}

          <select
            value={lang}
            onChange={(e) => setLang(e.target.value as OutputLanguage)}
            className="hidden h-8 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2 text-[12px] md:block"
          >
            <option value="id">ID</option>
            <option value="en">EN</option>
          </select>

          <select
            value={currency}
            onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
            className="hidden h-8 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2 text-[12px] md:block"
          >
            <option value="IDR">IDR</option>
            <option value="USD">USD</option>
          </select>

          <button
            type="button"
            onClick={handleRunAgent}
            disabled={runningAgent}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[12.5px] font-medium text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
          >
            {runningAgent ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
            {activeRun ? "Re-run" : "Run"}
          </button>

          {activeRun && (
            <>
              <button
                type="button"
                onClick={handleExportPdf}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[12.5px] font-medium text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
              >
                <Download className="h-3.5 w-3.5" />
                PDF
              </button>
              <button
                type="button"
                onClick={handleExportPptx}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[12.5px] font-medium text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
              >
                <Download className="h-3.5 w-3.5" />
                PPTX
              </button>
              {activeRun.status === "WAITING_APPROVAL" && (
                <button
                  type="button"
                  onClick={handleApproveRun}
                  disabled={approving}
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#10B981] px-3.5 text-[12.5px] font-medium text-white shadow-xs hover:bg-[#059669]"
                >
                  {approving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                  Approve
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {/* Real-Time SSE Live Progress Banner while Agent is Running */}
      {runningAgent && (
        <div className="mx-auto max-w-[1380px] px-6 pt-5">
          <div className="surface-card space-y-3 border-[#10B981]/30 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-4">
                {RUN_STREAM_STEPS.map((stStep) => {
                  const state = runStepStates[stStep.id];
                  const done = state === "done";
                  const active = state === "running";
                  return (
                    <div
                      key={stStep.id}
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
                      <span>{stStep.label}</span>
                    </div>
                  );
                })}
              </div>
              <span className="tabular-nums rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 font-mono text-[11px] text-[var(--text-secondary)]">
                {runElapsed.toFixed(1)}s live
              </span>
            </div>
            <div className="space-y-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-3 py-2 font-mono text-[11.5px]">
              {runLiveLogs.slice(-4).map((l, i) => (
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
        </div>
      )}

      {/* Persistent Error Banner if Run Fails */}
      {runError && !runningAgent && (
        <div className="mx-auto max-w-[1380px] px-6 pt-4">
          <div className="flex items-start justify-between gap-3 rounded-xl border border-rose-300/60 bg-rose-50 px-4 py-3 text-[12.5px] text-rose-900 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-200">
            <div>
              <strong>Live AI Run gagal:</strong> {runError}
            </div>
            <button
              type="button"
              onClick={() => setRunError(null)}
              className="shrink-0 text-[12px] font-medium underline opacity-80 hover:opacity-100"
            >
              Tutup
            </button>
          </div>
        </div>
      )}

      {/* Main Content Container: Spacious 2-Column Split */}
      <div className="mx-auto grid max-w-[1380px] grid-cols-1 gap-6 px-6 py-6 lg:grid-cols-12">
        {/* LEFT MAIN COLUMN (8 cols) */}
        <div className="min-w-0 space-y-5 lg:col-span-8">
          {/* Clean Pill Tab Bar */}
          <div className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-1 shadow-2xs">
            {tabs.map((t) => {
              const active = activeTab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-[13px] font-medium transition-all ${
                    active
                      ? "bg-[#10B981] text-white shadow-xs"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <span>{t.label}</span>
                  {t.count !== undefined && (
                    <span
                      className={`tabular-nums rounded-full px-1.5 py-0.5 font-mono text-[11px] ${
                        active ? "bg-white/20 text-white" : "bg-[var(--bg-subtle)] text-[var(--text-muted)]"
                      }`}
                    >
                      {t.count}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {activeRun?.llm_warning && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-[12.5px] text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
              <strong>Live AI fallback notice:</strong> {activeRun.llm_warning}
            </div>
          )}

          {!activeRun && activeTab !== "sources" && (
            <div className="surface-card px-6 py-14 text-center">
              <div className="text-[15px] font-semibold">No analysis yet</div>
              <p className="mt-1 text-[13px] text-[var(--text-muted)]">
                Generate KYC, deal sizing, and an 8-slide deck for {account.company_name}.
              </p>
              <button
                type="button"
                onClick={handleRunAgent}
                disabled={runningAgent}
                className="mt-4 inline-flex h-9 items-center gap-2 rounded-lg bg-[#10B981] px-4 text-[13px] font-medium text-white hover:bg-[#059669]"
              >
                {runningAgent ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                Run analysis
              </button>
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 1: OVERVIEW (VISUAL HERO + INTERACTIVE SIZER + PLAYBOOK)   */}
          {/* ============================================================== */}
          {activeTab === "overview" && activeRun && sizingPreview && (
            <div className="space-y-5">
              {/* Visual Hero Row: Value vs Inaction + Readiness Ring */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-12">
                <div className="surface-card flex flex-col justify-between p-5 md:col-span-7">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <div className="text-[12.5px] font-medium text-[var(--text-muted)]">
                        {sizingPreview.durationLabel} deal value
                      </div>
                      <div className="mt-1 tabular-nums text-[28px] font-semibold leading-tight tracking-[-0.03em] text-[var(--accent-strong)]">
                        {formatMoney(sizingPreview.totalIdr, currCode)}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-[12.5px] font-medium text-[var(--text-muted)]">
                        {sizingPreview.durationLabel} risk if delayed
                      </div>
                      <div className="mt-1 tabular-nums text-[20px] font-semibold text-[var(--status-danger)]">
                        {formatMoney(sizingPreview.coiIdr, currCode)}
                      </div>
                    </div>
                  </div>
                  {activeRun.cost_of_inaction_basis && (
                    <p className="mt-2 text-[12px] text-[var(--text-muted)]">{activeRun.cost_of_inaction_basis}</p>
                  )}

                  {/* Proportional Value vs Risk Visual Bar */}
                  <div className="mt-4 space-y-2">
                    <div className="flex h-3 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                      <div
                        className="h-full bg-[#10B981] transition-all duration-300"
                        style={{
                          width: `${Math.round(
                            (sizingPreview.totalIdr / Math.max(1, sizingPreview.totalIdr + sizingPreview.coiIdr)) * 100,
                          )}%`,
                        }}
                      />
                      <div className="h-full flex-1 bg-[#E11D48]/80" />
                    </div>
                    <div className="flex items-center justify-between text-[12px] text-[var(--text-muted)]">
                      <span>Est. payback ~{activeRun.payback_months ?? 14} months</span>
                      <button
                        type="button"
                        onClick={() => setShowFullBrief((v) => !v)}
                        className="font-medium text-[var(--accent-strong)] hover:underline"
                      >
                        {showFullBrief ? "Hide brief" : "Read executive brief"}
                      </button>
                    </div>
                  </div>

                  {showFullBrief && (
                    <p className="mt-3 border-t border-[var(--border-hairline)] pt-3 text-[13px] leading-relaxed text-[var(--text-secondary)]">
                      {activeRun.executive_summary}
                    </p>
                  )}
                </div>

                {/* Readiness Radial Gauge + MEDDPICC Mini Bars */}
                <div className="surface-card flex flex-col justify-between p-5 md:col-span-5">
                  <div className="flex items-center justify-between">
                    <span className="text-[12.5px] font-medium text-[var(--text-muted)]">Readiness</span>
                    <span className="text-[12px] text-[var(--text-muted)]">
                      {activeRun.meddpicc?.qualification_tier || "Scored"}
                    </span>
                  </div>

                  <div className="mt-3 flex items-center gap-4">
                    <div className="relative flex h-[90px] w-[90px] shrink-0 items-center justify-center">
                      <svg width="90" height="90" viewBox="0 0 90 90" className="-rotate-90">
                        <circle cx="45" cy="45" r={rR} fill="none" stroke="var(--bg-subtle)" strokeWidth="8" />
                        <circle
                          cx="45"
                          cy="45"
                          r={rR}
                          fill="none"
                          stroke={scoreColor(score)}
                          strokeWidth="8"
                          strokeLinecap="round"
                          strokeDasharray={rC}
                          strokeDashoffset={rOff}
                        />
                      </svg>
                      <div className="absolute inset-0 flex flex-col items-center justify-center">
                        <span className="tabular-nums text-[20px] font-semibold leading-none">{score}</span>
                        <span className="text-[10.5px] text-[var(--text-muted)]">/100</span>
                      </div>
                    </div>

                    {/* Visual Mini Bars for 8 Qualification Dimensions */}
                    <div className="flex h-[74px] flex-1 items-end gap-1.5 pt-2">
                      {(activeRun.meddpicc?.dimensions || []).map((d) => (
                        <div key={d.key} title={`${d.label}: ${d.score}%`} className="flex flex-1 flex-col items-center gap-1">
                          <div className="flex h-[52px] w-full items-end overflow-hidden rounded bg-[var(--bg-subtle)]">
                            <div
                              className="w-full rounded-t"
                              style={{ height: `${d.score}%`, backgroundColor: scoreColor(d.score) }}
                            />
                          </div>
                          <span className="font-mono text-[9.5px] text-[var(--text-muted)]">{d.key}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>

              {/* TRANSPARENT AI SOURCES & DATABASE MEMORY STRIP */}
              {activeRun.memory_sources_used && activeRun.memory_sources_used.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2.5 text-[11.5px]">
                  <span className="font-medium text-[var(--text-muted)]">AI grounded in:</span>
                  {activeRun.memory_sources_used.map((src) => (
                    <span
                      key={src}
                      className="rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 text-[var(--text-secondary)]"
                    >
                      {src}
                    </span>
                  ))}
                </div>
              )}

              {/* FLEXIBLE COMMERCIAL DEAL BUILDER + LIVE CHART */}
              <div className="surface-card overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-3.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <SlidersHorizontal className="h-4 w-4 text-[var(--accent-strong)]" strokeWidth={1.75} />
                    <h2 className="text-[14px] font-semibold text-[var(--text-primary)]">Commercial Deal Builder</h2>
                    <span className="text-[12px] text-[var(--text-muted)]">
                      {sizingPreview.rows.length} item · {sizingPreview.effMonths} bln ({sizingPreview.durationShortId})
                    </span>
                  </div>

                  {/* Contract Duration Presets + Custom Months */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    <div className="inline-flex items-center rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] p-0.5">
                      {DURATION_PRESETS.map((p) => {
                        const active = sizingPreview.effMonths === p.months;
                        return (
                          <button
                            key={p.months}
                            type="button"
                            onClick={() => {
                              setContractMonths(p.months);
                              setBuilderDirty(true);
                            }}
                            className={`rounded-md px-2 py-1 font-mono text-[11px] font-medium transition-colors ${
                              active
                                ? "bg-[#10B981] text-white shadow-2xs"
                                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                            }`}
                          >
                            {p.label}
                          </button>
                        );
                      })}
                    </div>
                    <label className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2 py-1 font-mono text-[11px] text-[var(--text-muted)]">
                      <input
                        type="number"
                        min={1}
                        max={120}
                        value={contractMonths}
                        onChange={(e) => {
                          const v = Math.max(1, Math.min(120, Number(e.target.value) || 12));
                          setContractMonths(v);
                          setBuilderDirty(true);
                        }}
                        className="w-10 bg-transparent text-right text-[11.5px] font-medium text-[var(--text-primary)] outline-none"
                      />
                      <span>bln</span>
                    </label>
                  </div>
                </div>

                {/* Action Bar: Add from Catalog / Add Custom / Save Deal Builder */}
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-app)]/50 px-5 py-2.5">
                  <div className="relative flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setCatalogPickerOpen((v) => !v)}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[12px] font-medium text-[var(--text-primary)] hover:border-[var(--accent)]"
                    >
                      <Plus className="h-3.5 w-3.5 text-[var(--accent-strong)]" />
                      From Catalog ({catalogSkus.length})
                    </button>
                    <button
                      type="button"
                      onClick={addCustomRowToBuilder}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[12px] font-medium text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Custom Item
                    </button>

                    {/* Catalog Picker Dropdown */}
                    {catalogPickerOpen && (
                      <div className="absolute left-0 top-10 z-20 w-[340px] max-w-[85vw] rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-2 shadow-lg">
                        <div className="flex items-center justify-between border-b border-[var(--border-hairline)] px-2 pb-1.5 text-[11.5px] font-medium text-[var(--text-muted)]">
                          <span>Pilih SKU dari My Company Catalog</span>
                          <button
                            type="button"
                            onClick={() => setCatalogPickerOpen(false)}
                            className="text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                          >
                            Close
                          </button>
                        </div>
                        {catalogSkus.length === 0 ? (
                          <div className="px-2 py-4 text-center text-[12px] text-[var(--text-muted)]">
                            Belum ada SKU di katalog. Upload file pricelist di menu <strong>My Company</strong> terlebih dahulu.
                          </div>
                        ) : (
                          <div className="mt-1 max-h-[240px] space-y-1 overflow-y-auto">
                            {catalogSkus.map((sku) => (
                              <button
                                key={sku.service_id}
                                type="button"
                                onClick={() => addCatalogSkuToBuilder(sku)}
                                className="flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-2 text-left transition-colors hover:bg-[var(--bg-subtle)]"
                              >
                                <div className="min-w-0">
                                  <div className="truncate text-[12.5px] font-medium text-[var(--text-primary)]">
                                    {sku.name}
                                  </div>
                                  <div className="font-mono text-[10.5px] text-[var(--text-muted)]">
                                    {sku.treatment} · {sku.service_id} · {sku.uom}
                                  </div>
                                </div>
                                <div className="shrink-0 text-right font-mono text-[11px] text-[var(--accent-strong)]">
                                  <div>OTC {(sku.otc_idr / 1_000_000).toFixed(0)}Jt</div>
                                  <div>MRC {(sku.mrc_idr / 1_000_000).toFixed(1)}Jt</div>
                                </div>
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {sizingPreview.dirty && (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setContractMonths(activeRun?.whitespace_opportunities?.[0]?.contract_months || 36);
                          setBuilderRows(buildInitialRows(activeRun));
                          setBuilderDirty(false);
                        }}
                        className="inline-flex h-8 items-center gap-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 text-[12px] text-[var(--text-secondary)]"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        Reset
                      </button>
                      <button
                        type="button"
                        onClick={handleSaveDealBuilder}
                        disabled={savingSizing}
                        className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#10B981] px-3.5 text-[12.5px] font-medium text-white shadow-xs hover:bg-[#059669]"
                      >
                        {savingSizing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                        Save Deal Builder &amp; Teach AI
                      </button>
                    </div>
                  )}
                </div>

                {/* Commercial Breakdown Summary Strip: Total OTC · Total MRC/bln · Total Contract */}
                <div className="grid grid-cols-3 divide-x divide-[var(--border-hairline)] border-b border-[var(--border-hairline)] bg-[var(--bg-surface)] text-left">
                  <div className="px-5 py-2.5">
                    <div className="text-[11px] font-medium text-[var(--text-muted)]">Total OTC (CapEx awal)</div>
                    <div className="mt-0.5 tabular-nums font-mono text-[14px] font-semibold text-[var(--text-primary)]">
                      {formatMoney(sizingPreview.totalOtcIdr, currCode)}
                    </div>
                  </div>
                  <div className="px-5 py-2.5">
                    <div className="text-[11px] font-medium text-[var(--text-muted)]">Total Bulanan (MRC/bln)</div>
                    <div className="mt-0.5 tabular-nums font-mono text-[14px] font-semibold text-[var(--text-primary)]">
                      {formatMoney(sizingPreview.totalMrcIdr, currCode)}
                    </div>
                  </div>
                  <div className="px-5 py-2.5">
                    <div className="text-[11px] font-medium text-[var(--text-muted)]">
                      Total Kontrak ({sizingPreview.durationShortId})
                    </div>
                    <div className="mt-0.5 tabular-nums font-mono text-[14px] font-semibold text-[var(--accent-strong)]">
                      {formatMoney(sizingPreview.totalIdr, currCode)}
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-1 divide-y divide-[var(--border-hairline)] xl:grid-cols-12 xl:divide-x xl:divide-y-0">
                  {/* Editable Line Items List */}
                  <div className="divide-y divide-[var(--border-hairline)] xl:col-span-7">
                    {sizingPreview.rows.map((row, idx) => {
                      const maxRange = Math.max(20, Math.ceil(row.units * 3));
                      const step = row.units < 5 ? 0.5 : 1;
                      const isCatalog = row.pricing_source === "catalog";
                      return (
                        <div key={row.uid} className="px-5 py-3.5">
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0 flex-1 space-y-1.5">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <span
                                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                                  style={{ backgroundColor: BAR_COLORS[idx % BAR_COLORS.length] }}
                                />
                                <select
                                  value={TREATMENT_OPTIONS.includes(row.treatment) ? row.treatment : "ICT Service"}
                                  onChange={(e) => updateBuilderRow(row.uid, { treatment: e.target.value })}
                                  className="h-6 rounded border border-[var(--border-hairline)] bg-[var(--bg-app)] px-1.5 text-[11.5px] font-medium text-[var(--text-primary)]"
                                >
                                  {TREATMENT_OPTIONS.map((t) => (
                                    <option key={t} value={t}>
                                      {t}
                                    </option>
                                  ))}
                                </select>
                                <span className="font-mono text-[11px] text-[var(--text-muted)]">{row.matched_sku}</span>
                                <span
                                  className="rounded-full px-2 py-0.5 text-[10.5px] font-medium"
                                  style={{
                                    backgroundColor: isCatalog ? "var(--status-ok-bg)" : "var(--status-warn-bg)",
                                    color: isCatalog ? "var(--status-ok)" : "var(--status-warn)",
                                  }}
                                >
                                  {isCatalog ? "From catalog" : "AI estimate"}
                                </span>
                              </div>
                              <input
                                type="text"
                                value={row.solution_name}
                                onChange={(e) => updateBuilderRow(row.uid, { solution_name: e.target.value })}
                                className="w-full rounded border border-transparent bg-transparent px-1 py-0.5 text-[13px] font-medium text-[var(--text-primary)] hover:border-[var(--border-hairline)] focus:border-[var(--accent)] focus:bg-[var(--bg-app)] focus:outline-none"
                              />
                              {row.sizing_assumption && (
                                <div className="px-1 text-[11.5px] text-[var(--text-muted)]">
                                  {row.sizing_assumption}
                                </div>
                              )}
                            </div>

                            <div className="flex shrink-0 items-center gap-2">
                              <div className="text-right tabular-nums text-[14px] font-semibold text-[var(--text-primary)]">
                                <span className={sizingPreview.dirty ? "text-[var(--accent-strong)]" : ""}>
                                  {formatMoney(row.previewIdr, currCode)}
                                </span>
                              </div>
                              <button
                                type="button"
                                onClick={() => removeBuilderRow(row.uid)}
                                disabled={sizingPreview.rows.length <= 1}
                                title={
                                  sizingPreview.rows.length <= 1
                                    ? "Minimal 1 solusi diperlukan"
                                    : "Hapus solusi dari deal ini"
                                }
                                className="rounded-md p-1 text-[var(--text-muted)] hover:bg-[var(--status-danger-bg)] hover:text-[var(--status-danger)] disabled:opacity-30"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </div>

                          {/* Qty Slider + Qty Number + Editable Unit Label */}
                          <div className="mt-2.5 flex items-center gap-2.5">
                            <input
                              type="range"
                              min={step}
                              max={maxRange}
                              step={step}
                              value={Math.min(maxRange, row.units)}
                              onChange={(e) => updateBuilderRow(row.uid, { unit_count: Number(e.target.value) })}
                              className="h-1.5 flex-1 accent-[#10B981]"
                            />
                            <input
                              type="number"
                              min={0.5}
                              max={5000}
                              step={step}
                              value={row.units}
                              onChange={(e) => {
                                const val = Number(e.target.value);
                                if (val > 0) updateBuilderRow(row.uid, { unit_count: val });
                              }}
                              className="h-7 w-16 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2 text-right tabular-nums font-mono text-[12px]"
                            />
                            <input
                              type="text"
                              value={row.unit_label}
                              onChange={(e) => updateBuilderRow(row.uid, { unit_label: e.target.value })}
                              placeholder="Unit"
                              className="h-7 w-24 rounded-md border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2 text-[11.5px] text-[var(--text-secondary)]"
                            />
                          </div>

                          {/* Transparent Editable Unit Pricing (OTC + MRC in Juta IDR + Billing Model) */}
                          <div className="mt-2 flex flex-wrap items-center gap-3 text-[11.5px] text-[var(--text-muted)]">
                            <label className="inline-flex items-center gap-1.5">
                              <span>OTC (Jt):</span>
                              <input
                                type="number"
                                min={0}
                                step={1}
                                value={row.otcM}
                                onChange={(e) =>
                                  updateBuilderRow(row.uid, { otcM: Math.max(0, Number(e.target.value) || 0) })
                                }
                                className="h-6 w-20 rounded border border-[var(--border-hairline)] bg-[var(--bg-app)] px-1.5 text-right tabular-nums font-mono text-[11.5px] text-[var(--text-primary)]"
                              />
                            </label>
                            <label className="inline-flex items-center gap-1.5">
                              <span>MRC/bln (Jt):</span>
                              <input
                                type="number"
                                min={0}
                                step={0.5}
                                value={row.mrcM}
                                onChange={(e) =>
                                  updateBuilderRow(row.uid, { mrcM: Math.max(0, Number(e.target.value) || 0) })
                                }
                                className="h-6 w-20 rounded border border-[var(--border-hairline)] bg-[var(--bg-app)] px-1.5 text-right tabular-nums font-mono text-[11.5px] text-[var(--text-primary)]"
                              />
                            </label>
                            <select
                              value={BILLING_OPTIONS.includes(row.billing_model) ? row.billing_model : "OTC+MRC"}
                              onChange={(e) => updateBuilderRow(row.uid, { billing_model: e.target.value })}
                              className="h-6 rounded border border-[var(--border-hairline)] bg-[var(--bg-app)] px-1.5 font-mono text-[11px] text-[var(--text-secondary)]"
                            >
                              {BILLING_OPTIONS.map((b) => (
                                <option key={b} value={b}>
                                  {b}
                                </option>
                              ))}
                            </select>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {/* Live Mix Chart */}
                  <div className="flex flex-col justify-between p-5 xl:col-span-5">
                    <div className="flex items-center justify-between text-[12px] text-[var(--text-muted)]">
                      <span>Solution mix ({sizingPreview.durationShortId})</span>
                      <span className="font-mono">{currCode === "IDR" ? "Miliar IDR" : "K USD"}</span>
                    </div>
                    <div className="mt-3 h-[210px] w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={sizingPreview.chartData} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
                          <XAxis
                            dataKey="name"
                            axisLine={false}
                            tickLine={false}
                            tick={{ fill: "var(--text-muted)", fontSize: 11 }}
                          />
                          <Tooltip
                            cursor={{ fill: "var(--bg-subtle)" }}
                            contentStyle={{
                              backgroundColor: "var(--bg-surface)",
                              border: "1px solid var(--border-hairline)",
                              borderRadius: "10px",
                              fontSize: "12px",
                              color: "var(--text-primary)",
                            }}
                          />
                          <Bar dataKey="value" radius={[6, 6, 0, 0]} maxBarSize={42}>
                            {sizingPreview.chartData.map((_, idx) => (
                              <Cell key={idx} fill={BAR_COLORS[idx % BAR_COLORS.length]} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </div>

              {/* Progressive Disclosure Playbook (Only 1 section open at a time!) */}
              <div className="surface-card overflow-hidden">
                <div className="flex items-center justify-between border-b border-[var(--border-hairline)] px-5 py-3">
                  <div className="flex items-center gap-1 rounded-lg bg-[var(--bg-subtle)] p-0.5 text-[12.5px]">
                    {(
                      [
                        { id: "plan", label: "90-Day Plan" },
                        { id: "swot", label: "SWOT" },
                        { id: "score", label: "Qualification" },
                      ] as const
                    ).map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => setPlaybookTab(p.id)}
                        className={`rounded-md px-3 py-1 font-medium transition-all ${
                          playbookTab === p.id
                            ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                            : "text-[var(--text-muted)]"
                        }`}
                      >
                        {p.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="p-5">
                  {playbookTab === "plan" && (
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                      {(activeRun.mutual_action_plan || []).map((m, idx) => (
                        <div key={idx} className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-app)]/60 p-4">
                          <span className="rounded-full bg-[var(--accent-soft)] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[var(--accent-strong)]">
                            {m.phase}
                          </span>
                          <div className="mt-2 font-semibold text-[var(--text-primary)]">{m.milestone}</div>
                          <div className="mt-0.5 text-[12px] text-[var(--text-muted)]">{m.owner}</div>
                          <p className="mt-2.5 text-[12.5px] leading-relaxed text-[var(--text-secondary)]">
                            {m.deliverable}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}

                  {playbookTab === "swot" && activeRun.swot && (
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {(
                        [
                          { title: "Strengths", dot: "#10B981", items: activeRun.swot.strengths },
                          { title: "Weaknesses", dot: "#F59E0B", items: activeRun.swot.weaknesses },
                          { title: "Opportunities", dot: "#2563EB", items: activeRun.swot.opportunities },
                          { title: "Threats", dot: "#E11D48", items: activeRun.swot.threats },
                        ] as const
                      ).map((q) => (
                        <div key={q.title} className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-app)]/50 p-4">
                          <div className="flex items-center gap-2 text-[13px] font-semibold">
                            <span className="h-2 w-2 rounded-full" style={{ backgroundColor: q.dot }} />
                            {q.title}
                          </div>
                          <ul className="mt-2 space-y-1.5 text-[12.5px] text-[var(--text-secondary)]">
                            {q.items.slice(0, 3).map((x, i) => (
                              <li key={i}>• {x}</li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  )}

                  {playbookTab === "score" && activeRun.meddpicc && (
                    <div className="divide-y divide-[var(--border-hairline)]">
                      {activeRun.meddpicc.dimensions.map((d) => (
                        <div key={d.key} className="grid grid-cols-1 gap-2 py-2.5 sm:grid-cols-12 sm:items-center">
                          <div className="sm:col-span-4">
                            <div className="text-[13px] font-medium">{d.label}</div>
                            <div className="mt-1 flex items-center gap-2">
                              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--bg-subtle)]">
                                <div
                                  className="h-full rounded-full"
                                  style={{ width: `${d.score}%`, backgroundColor: scoreColor(d.score) }}
                                />
                              </div>
                              <span className="tabular-nums font-mono text-[11.5px]">{d.score}%</span>
                            </div>
                          </div>
                          <div className="text-[12.5px] text-[var(--text-secondary)] sm:col-span-8">{d.next_action}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 2: PITCH DECK STUDIO (8 SLIDES)                            */}
          {/* ============================================================== */}
          {activeTab === "pitch" && activeRun && (
            <LivePitchDeckPreview
              companyName={account.company_name}
              slides={activeRun.pitch_slides}
              evidenceMap={activeRun.evidence_map}
              kycProfile={activeRun.kyc_profile}
              audience={audience}
              onAudienceChange={setAudience}
              onDownloadPptx={handleExportPptx}
            />
          )}

          {/* ============================================================== */}
          {/* TAB 3: PEOPLE & COMPETITIVE EDGE                               */}
          {/* ============================================================== */}
          {activeTab === "people" && activeRun && (
            <div className="space-y-5">
              {/* 2x2 Stakeholder Cards (Click to expand questions) */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {activeRun.buying_committee.map((p, idx) => {
                  const open = openPersonaIdx === idx;
                  return (
                    <div key={p.role} className="surface-card p-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="font-semibold text-[var(--text-primary)]">{p.role}</div>
                          <span className="mt-1 inline-block rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 text-[11px] font-medium text-[var(--text-secondary)]">
                            {p.influence}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => setOpenPersonaIdx(open ? null : idx)}
                          className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-subtle)]"
                        >
                          {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                        </button>
                      </div>
                      <p className="mt-3 text-[13px] leading-relaxed text-[var(--text-secondary)]">{p.value_hook}</p>

                      {open && (
                        <div className="mt-3 space-y-2 border-t border-[var(--border-hairline)] pt-3 text-[12.5px]">
                          <div className="font-medium text-[var(--text-primary)]">Ask in discovery:</div>
                          {p.discovery_questions.map((q, i) => (
                            <p key={i} className="text-[var(--text-secondary)]">
                              “{q}”
                            </p>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              {/* Competitor Comparison */}
              {activeRun.battlecard && (
                <div className="surface-card overflow-hidden">
                  <div className="border-b border-[var(--border-hairline)] px-5 py-3 text-[13.5px] font-semibold">
                    vs. {activeRun.battlecard.incumbent_name}
                  </div>
                  <div className="grid grid-cols-1 divide-y divide-[var(--border-hairline)] md:grid-cols-2 md:divide-x md:divide-y-0">
                    <div className="p-5">
                      <div className="text-[12.5px] font-semibold text-[var(--status-danger)]">Their gaps</div>
                      <ul className="mt-2.5 space-y-2 text-[13px] text-[var(--text-secondary)]">
                        {activeRun.battlecard.incumbent_vulnerabilities.map((v, i) => (
                          <li key={i}>• {v}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="p-5">
                      <div className="text-[12.5px] font-semibold text-[var(--accent-strong)]">How we win</div>
                      <ul className="mt-2.5 space-y-2 text-[13px] text-[var(--text-primary)]">
                        {activeRun.battlecard.displacement_plays.map((pl, i) => (
                          <li key={i}>✓ {pl}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              )}

              {/* Objection Defense */}
              {activeRun.red_team_critiques.length > 0 && (
                <div className="surface-card divide-y divide-[var(--border-hairline)] overflow-hidden">
                  <div className="px-5 py-3 text-[13.5px] font-semibold">Likely objections</div>
                  {activeRun.red_team_critiques.map((rt) => {
                    const open = openCritiqueId === rt.critique_id;
                    return (
                      <div key={rt.critique_id} className="px-5 py-3.5">
                        <button
                          type="button"
                          onClick={() => setOpenCritiqueId(open ? null : rt.critique_id)}
                          className="flex w-full items-center justify-between gap-3 text-left"
                        >
                          <div>
                            <span className="text-[12px] font-semibold text-[var(--accent-strong)]">{rt.persona}</span>
                            <div className="mt-0.5 text-[13px] font-medium text-[var(--text-primary)]">{rt.challenge}</div>
                          </div>
                          {open ? <ChevronUp className="h-4 w-4 shrink-0" /> : <ChevronDown className="h-4 w-4 shrink-0" />}
                        </button>
                        {open && (
                          <div className="mt-3 space-y-2 border-t border-[var(--border-hairline)] pt-3 text-[12.5px] text-[var(--text-secondary)]">
                            <p>
                              <strong className="text-[var(--text-primary)]">Response:</strong> {rt.counter_argument}
                            </p>
                            <p className="italic">Ask back: “{rt.landmine_question}”</p>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 4: SOURCES, VISUAL AGENT FLOW & AUTOMATION                 */}
          {/* ============================================================== */}
          {activeTab === "sources" && (
            <div className="space-y-5">
              {/* Quick Add Source Card */}
              <div className="surface-card p-4">
                <div className="flex flex-wrap items-center gap-1.5 border-b border-[var(--border-hairline)] pb-3">
                  {(
                    [
                      { id: "search", label: "Web search", icon: Search },
                      { id: "url", label: "URL", icon: Globe },
                      { id: "upload", label: "PDF / File", icon: Upload },
                      { id: "paste", label: "Note", icon: StickyNote },
                    ] as const
                  ).map((m) => {
                    const Icon = m.icon;
                    return (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => setIntakeMode(m.id)}
                        className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-[12.5px] font-medium transition-colors ${
                          intakeMode === m.id
                            ? "bg-[var(--accent-soft)] text-[var(--accent-strong)]"
                            : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
                        }`}
                      >
                        <Icon className="h-3.5 w-3.5" />
                        {m.label}
                      </button>
                    );
                  })}
                </div>

                {intakeMode === "upload" ? (
                  <div className="mt-3 flex items-center justify-between gap-3">
                    <span className="text-[13px] text-[var(--text-secondary)]">
                      Upload Annual Report, RFP, or company PDF.
                    </span>
                    <input
                      ref={uploadInputRef}
                      type="file"
                      multiple
                      accept=".pdf,.docx,.xlsx,.csv,.txt"
                      onChange={(e) => handleFileUpload(e.target.files)}
                      className="hidden"
                    />
                    <button
                      type="button"
                      disabled={ingesting}
                      onClick={() => uploadInputRef.current?.click()}
                      className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#10B981] px-4 text-[13px] font-medium text-white"
                    >
                      {ingesting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
                      Upload
                    </button>
                  </div>
                ) : (
                  <form onSubmit={handleSignalAction} className="mt-3 flex flex-col gap-2 sm:flex-row">
                    {intakeMode === "search" && (
                      <input
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        placeholder={`Search news for ${account.company_name}...`}
                        className="h-9 flex-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-3 text-[13px]"
                      />
                    )}
                    {intakeMode === "url" && (
                      <input
                        value={urlInput}
                        onChange={(e) => setUrlInput(e.target.value)}
                        placeholder="https://company.co.id/news"
                        className="h-9 flex-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-3 text-[13px]"
                      />
                    )}
                    {intakeMode === "paste" && (
                      <input
                        value={pasteBody}
                        onChange={(e) => setPasteBody(e.target.value)}
                        placeholder="Paste meeting note or field update..."
                        className="h-9 flex-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-3 text-[13px]"
                      />
                    )}
                    <button
                      type="submit"
                      disabled={ingesting}
                      className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-[#10B981] px-4 text-[13px] font-medium text-white hover:bg-[#059669]"
                    >
                      {ingesting && <Loader2 className="h-4 w-4 animate-spin" />}
                      Add
                    </button>
                  </form>
                )}
              </div>

              {/* Clean Sources List */}
              <div className="surface-card divide-y divide-[var(--border-hairline)] overflow-hidden">
                <div className="flex items-center justify-between px-5 py-3 text-[13.5px] font-semibold">
                  <span>Sources ({signals.length})</span>
                </div>
                {signals.map((s) => (
                  <div key={s.signal_id} className="flex items-start justify-between gap-3 px-5 py-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[11px] text-[var(--text-secondary)]">
                          {s.source_badge}
                        </span>
                        <span className="truncate font-medium text-[var(--text-primary)]">{s.title}</span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-[12.5px] text-[var(--text-secondary)]">{s.excerpt}</p>
                    </div>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.deleteSignal(account.account_id, s.signal_id, token);
                        await onRefresh();
                        notify("info", "Source removed.");
                      }}
                      className="rounded-lg p-1.5 text-[var(--text-muted)] hover:text-[var(--status-danger)]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>

              {/* Visual SVG Agent Workflow Diagram */}
              {activeRun && (
                <div className="surface-card p-5">
                  <div className="mb-3 flex items-center justify-between">
                    <h3 className="text-[13.5px] font-semibold">AI workflow</h3>
                    <span className="font-mono text-[11.5px] text-[var(--text-muted)]">
                      {activeRun.revision_count} review loop · {activeRun.pii_redacted_count} PII masked
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <svg viewBox="0 0 800 118" className="h-auto w-full min-w-[620px]">
                      <defs>
                        <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--text-muted)" />
                        </marker>
                      </defs>
                      {[
                        [116, 42, 144, 42],
                        [250, 42, 278, 42],
                        [384, 42, 412, 42],
                        [518, 42, 546, 42],
                        [652, 42, 680, 42],
                      ].map(([x1, y1, x2, y2], idx) => (
                        <line key={idx} x1={x1} y1={y1} x2={x2} y2={y2} stroke="var(--border-strong)" strokeWidth="1.5" markerEnd="url(#arr)" />
                      ))}
                      <path
                        d="M 331 66 C 331 100, 197 100, 197 68"
                        fill="none"
                        stroke="#10B981"
                        strokeWidth="1.5"
                        strokeDasharray="4 3"
                        markerEnd="url(#arr)"
                      />
                      <text x="264" y="108" textAnchor="middle" fill="#059669" fontSize="10" fontFamily="ui-monospace, monospace">
                        self-critique loop
                      </text>
                      {[
                        { id: "harvester", label: "KYC & Web", x: 10 },
                        { id: "strategist", label: "Strategy", x: 144 },
                        { id: "redteam", label: "Review", x: 278 },
                        { id: "deck_synthesizer", label: "8 Slides", x: 412 },
                        { id: "hitl_gate", label: "Approval", x: 546 },
                        { id: "dispatcher", label: "Actions", x: 680 },
                      ].map((n) => {
                        const info = traceMap[n.id];
                        const ok = info?.status === "completed" || info?.status === "looped";
                        const wait = info?.status === "waiting";
                        return (
                          <g key={n.id} transform={`translate(${n.x}, 18)`}>
                            <rect
                              width="106"
                              height="48"
                              rx="10"
                              fill="var(--bg-app)"
                              stroke={ok ? "#10B981" : wait ? "#F59E0B" : "var(--border-strong)"}
                              strokeWidth="1.4"
                            />
                            <circle cx="14" cy="18" r="3.5" fill={ok ? "#10B981" : wait ? "#F59E0B" : "var(--text-muted)"} />
                            <text x="23" y="21" fill="var(--text-primary)" fontSize="11" fontWeight="600" fontFamily="system-ui, sans-serif">
                              {n.label}
                            </text>
                            <text x="14" y="37" fill="var(--text-muted)" fontSize="9.5" fontFamily="ui-monospace, monospace">
                              {info ? `${info.ms}ms` : "pending"}
                            </text>
                          </g>
                        );
                      })}
                    </svg>
                  </div>
                </div>
              )}

              {/* Actions: Outreach + Watchlist + RFP Handoff */}
              {activeRun && (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div className="surface-card space-y-3 p-5">
                    <div className="text-[13.5px] font-semibold">Outreach</div>
                    {activeRun.outbound_sequence ? (
                      <div className="flex flex-wrap gap-2">
                        <a
                          href={`mailto:?subject=${encodeURIComponent(activeRun.outbound_sequence.executive_email_subject)}&body=${encodeURIComponent(activeRun.outbound_sequence.executive_email_body)}`}
                          className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#10B981] px-3 text-[12.5px] font-medium text-white"
                        >
                          <Mail className="h-3.5 w-3.5" />
                          Email
                        </a>
                        <a
                          href={`https://wa.me/?text=${encodeURIComponent(activeRun.outbound_sequence.whatsapp_brief)}`}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] px-3 text-[12.5px] font-medium"
                        >
                          <MessageSquare className="h-3.5 w-3.5" />
                          WhatsApp
                        </a>
                        <button
                          type="button"
                          onClick={() => {
                            navigator.clipboard.writeText(activeRun.outbound_sequence?.linkedin_dm || "");
                            notify("success", "LinkedIn DM copied.");
                          }}
                          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] px-3 text-[12.5px] font-medium"
                        >
                          <Copy className="h-3.5 w-3.5" />
                          LinkedIn
                        </button>
                        <button
                          type="button"
                          onClick={handleExportIcs}
                          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] px-3 text-[12.5px] font-medium"
                        >
                          <Calendar className="h-3.5 w-3.5" />
                          Invite .ics
                        </button>
                      </div>
                    ) : (
                      <div className="flex items-center justify-between gap-2 text-[12.5px] text-[var(--text-muted)]">
                        <span>Approve run to unlock email &amp; WhatsApp drafts.</span>
                        <button
                          type="button"
                          onClick={handleApproveRun}
                          className="rounded-lg bg-[#10B981] px-3 py-1.5 text-[12px] font-medium text-white"
                        >
                          Approve
                        </button>
                      </div>
                    )}
                  </div>

                  <div className="surface-card space-y-3 p-5">
                    <div className="text-[13.5px] font-semibold">Automation &amp; handoff</div>
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        value={watchInterval}
                        onChange={async (e) => {
                          const hrs = Number(e.target.value);
                          setWatchInterval(hrs);
                          await api.setWatchSchedule(account.account_id, { interval_hours: hrs, auto_webhook_on_delta: true }, token);
                          await onRefresh();
                          notify("success", hrs > 0 ? `Auto-scan every ${hrs}h.` : "Paused.");
                        }}
                        className="h-8 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2.5 text-[12.5px]"
                      >
                        <option value={6}>Every 6h</option>
                        <option value={24}>Daily</option>
                        <option value={168}>Weekly</option>
                        <option value={0}>Paused</option>
                      </select>
                      <button
                        type="button"
                        disabled={triggeringWatch}
                        onClick={async () => {
                          setTriggeringWatch(true);
                          try {
                            const res = await api.triggerAutomationNow(account.account_id, token);
                            await onRefresh();
                            notify("success", res.summary);
                          } finally {
                            setTriggeringWatch(false);
                          }
                        }}
                        className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] px-3 text-[12.5px] font-medium"
                      >
                        {triggeringWatch ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radar className="h-3.5 w-3.5" />}
                        Scan
                      </button>
                      <button
                        type="button"
                        disabled={dispatchingHooks}
                        onClick={async () => {
                          setDispatchingHooks(true);
                          try {
                            const res = await api.dispatchWebhooksManual(account.account_id, activeRun.run_id, token);
                            await onRefresh();
                            notify("success", `Sent ${res.dispatched} webhook(s).`);
                          } finally {
                            setDispatchingHooks(false);
                          }
                        }}
                        className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] px-3 text-[12.5px] font-medium"
                      >
                        {dispatchingHooks ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                        Webhooks ({webhooks.length})
                      </button>
                      <button
                        type="button"
                        disabled={handingOff}
                        onClick={async () => {
                          setHandingOff(true);
                          try {
                            const res = await api.handoffToRfp(account.account_id, activeRun.run_id, token);
                            await onRefresh();
                            notify("success", res.message);
                          } finally {
                            setHandingOff(false);
                          }
                        }}
                        className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#0F172A] px-3 text-[12.5px] font-medium text-white dark:bg-white dark:text-[#0F172A]"
                      >
                        {handingOff ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ArrowUpRight className="h-3.5 w-3.5" />}
                        Send to RFP App
                      </button>
                    </div>
                    {auditLogs.length > 0 && (
                      <div className="pt-1 text-[11.5px] text-[var(--text-muted)]">
                        Last event: <span className="font-mono">{auditLogs[0].action}</span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* RIGHT COMPACT KYC INSPECTOR RAIL (4 cols) */}
        <aside className="space-y-4 lg:col-span-4">
          <div className="lg:sticky lg:top-[130px] space-y-4">
            {/* Compact Company KYC Card */}
            <div className="surface-card p-5">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[14px] font-semibold text-[var(--text-primary)]">Company KYC</h2>
                <span
                  className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11.5px] font-medium"
                  style={{ backgroundColor: rk.bg, color: rk.fg }}
                >
                  <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: rk.fg }} />
                  {rk.label}
                </span>
              </div>

              {kyc ? (
                <div className="mt-4 space-y-4">
                  {kyc.core_business && (
                    <p className="text-[12.5px] leading-relaxed text-[var(--text-secondary)]">
                      {kyc.core_business}
                    </p>
                  )}
                  {/* 2x2 Crisp Fact Grid */}
                  <div className="grid grid-cols-2 gap-2.5">
                    <div className="rounded-lg bg-[var(--bg-app)] p-3">
                      <div className="text-[11px] text-[var(--text-muted)]">Scale</div>
                      <div className="mt-0.5 text-[12.5px] font-medium leading-snug text-[var(--text-primary)]">
                        {kyc.operational_scale}
                      </div>
                    </div>
                    <div className="rounded-lg bg-[var(--bg-app)] p-3">
                      <div className="text-[11px] text-[var(--text-muted)]">Est. IT spend</div>
                      <div className="mt-0.5 text-[12.5px] font-medium leading-snug text-[var(--text-primary)]">
                        {kyc.estimated_it_spend_tier}
                      </div>
                    </div>
                    <div className="rounded-lg bg-[var(--bg-app)] p-3">
                      <div className="text-[11px] text-[var(--text-muted)]">Payment terms</div>
                      <div className="mt-0.5 text-[12.5px] font-medium leading-snug text-[var(--text-primary)]">
                        {kyc.recommended_payment_terms.split("·")[0].trim()}
                      </div>
                    </div>
                    <div className="rounded-lg bg-[var(--bg-app)] p-3">
                      <div className="text-[11px] text-[var(--text-muted)]">Budget cycle</div>
                      <div className="mt-0.5 text-[12.5px] font-medium leading-snug text-[var(--text-primary)]">
                        {kyc.capex_cycle.split("·")[0].trim()}
                      </div>
                    </div>
                  </div>

                  {/* Installed Tech Chips */}
                  <div>
                    <div className="text-[11.5px] font-medium text-[var(--text-muted)]">Tech stack</div>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {kyc.installed_tech_stack.map((tech, idx) => (
                        <span
                          key={idx}
                          className="rounded-md border border-[var(--border-hairline)] bg-[var(--bg-app)] px-2 py-0.5 text-[11.5px] text-[var(--text-secondary)]"
                        >
                          {tech}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Progressive Disclosure for Legal / HQ / Compliance */}
                  <button
                    type="button"
                    onClick={() => setShowKycMore((v) => !v)}
                    className="flex w-full items-center justify-between border-t border-[var(--border-hairline)] pt-3 text-[12px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  >
                    <span>Legal &amp; compliance details</span>
                    {showKycMore ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                  </button>

                  {showKycMore && (
                    <dl className="space-y-2.5 text-[12px]">
                      <div>
                        <dt className="text-[var(--text-muted)]">Ownership</dt>
                        <dd className="text-[var(--text-primary)]">
                          {kyc.ownership_status} {kyc.stock_ticker ? `· ${kyc.stock_ticker}` : ""}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-[var(--text-muted)]">Headquarters</dt>
                        <dd className="text-[var(--text-primary)]">{kyc.headquarters}</dd>
                      </div>
                      <div>
                        <dt className="text-[var(--text-muted)]">Compliance</dt>
                        <dd className="text-[var(--text-secondary)]">{kyc.npwp_nib_compliance_note}</dd>
                      </div>
                    </dl>
                  )}
                </div>
              ) : (
                <p className="mt-3 text-[12.5px] text-[var(--text-muted)]">
                  Run analysis to populate company KYC details.
                </p>
              )}
            </div>

            {/* Compact Steer AI Box */}
            {activeRun && (
              <form onSubmit={handleSteerRevise} className="surface-card p-5">
                <div className="text-[13.5px] font-semibold text-[var(--text-primary)]">Update with field note</div>
                <textarea
                  rows={2}
                  value={fieldIntel}
                  onChange={(e) => setFieldIntel(e.target.value)}
                  placeholder='e.g. "CFO wants 100% OpEx 36m"'
                  className="mt-2.5 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-app)] p-2.5 text-[13px] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)]"
                />
                <button
                  type="submit"
                  disabled={revising || !fieldIntel.trim()}
                  className="mt-2.5 inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-lg bg-[#10B981] px-3 text-[13px] font-medium text-white shadow-xs transition-colors hover:bg-[#059669] disabled:opacity-45"
                >
                  {revising ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                  Regenerate v{activeRun.version + 1}
                </button>
              </form>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
