"use client";

import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  Presentation,
  MessageSquareText,
  BookmarkCheck,
  CheckCircle2,
  XCircle,
  ArrowRight,
  FileText,
} from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import type { AgentRunState, PitchSlide } from "@/lib/types";

interface LivePitchDeckPreviewProps {
  companyName: string;
  run: AgentRunState;
  onDownloadPptx: () => void;
  onDownloadPdf: () => void;
  onInspectEvidence: (evidenceId: string) => void;
}

const CHART_COLORS = ["#10B981", "#2563EB", "#6366F1", "#D97706", "#E11D48"];

export default function LivePitchDeckPreview({
  companyName,
  run,
  onDownloadPptx,
  onDownloadPdf,
  onInspectEvidence,
}: LivePitchDeckPreviewProps) {
  const slides: PitchSlide[] = run.pitch_slides || [];
  const [idx, setIdx] = useState(0);
  const [showNotes, setShowNotes] = useState(true);

  if (slides.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] p-12 text-center">
        <Presentation className="mx-auto h-10 w-10 text-[var(--text-muted)]" />
        <p className="mt-3 text-sm font-medium">No Pitching Deck generated yet.</p>
      </div>
    );
  }

  const current = slides[Math.min(idx, slides.length - 1)];
  const vd = (current.visual_data || {}) as Record<string, unknown>;
  const isCover = current.layout === "cover";

  const coverKpis = (vd.cover_kpis as Array<{ label: string; value: string }>) || [];
  const signalCards =
    (vd.signal_cards as Array<{ id: string; badge: string; category: string; title: string; excerpt: string }>) || [];
  const beforeItems = (vd.before_items as string[]) || [];
  const afterItems = (vd.after_items as string[]) || [];
  const archCols =
    (vd.architecture_columns as Array<{
      phase: string;
      treatment: string;
      solution: string;
      sku: string;
      billing: string;
      value_str: string;
      rationale: string;
    }>) || [];
  const kpiStrip = (vd.kpi_strip as Array<{ label: string; value: string }>) || [];
  const chartBars = (vd.chart_bars as Array<{ label: string; value: number; unit: string }>) || [];
  const incGaps = (vd.incumbent_gaps as string[]) || [];
  const ourAdvs = (vd.our_advantages as string[]) || [];
  const defenses = (vd.defenses as Array<{ persona: string; defense: string }>) || [];
  const roadmapPhases =
    (vd.roadmap_phases as Array<{ phase: string; milestone: string; owner: string; deliverable: string; success_kpi: string }>) ||
    [];

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold">Consulting-Grade Executive POV Pitching Deck (16:9)</h3>
          <p className="text-xs text-[var(--text-muted)]">
            7 distinct visual consulting layouts · Matches the exported `.pptx` file 1:1.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setShowNotes((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition ${
              showNotes
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-500"
                : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)]"
            }`}
          >
            <MessageSquareText className="h-3.5 w-3.5" />
            Talk Track
          </button>
          <button
            onClick={onDownloadPdf}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3.5 py-2 text-xs font-semibold hover:border-emerald-500 hover:text-emerald-500"
          >
            <FileText className="h-3.5 w-3.5" />
            Account Plan (.pdf)
          </button>
          <button
            onClick={onDownloadPptx}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-emerald-600"
          >
            <Download className="h-3.5 w-3.5" />
            Download Pitch Deck (.pptx)
          </button>
        </div>
      </div>

      {/* 16:9 Consulting Slide Canvas */}
      <div className="overflow-hidden rounded-2xl border border-[var(--border-subtle)] shadow-xl">
        <div className="h-1.5 w-full bg-emerald-500" />
        <AnimatePresence mode="wait">
          <motion.div
            key={current.slide_number}
            initial={{ opacity: 0, x: 14 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -14 }}
            transition={{ duration: 0.2 }}
            className={`min-h-[450px] p-6 sm:p-8 flex flex-col justify-between ${
              isCover ? "bg-[#0F172A] text-slate-50" : "bg-[var(--bg-surface)] text-[var(--text-primary)]"
            }`}
          >
            {/* SLIDE 1: DARK EXECUTIVE COVER */}
            {isCover ? (
              <div className="grid flex-1 grid-cols-1 gap-6 lg:grid-cols-12 items-center">
                <div className="lg:col-span-8 space-y-4">
                  <div className="text-[11px] font-bold uppercase tracking-widest text-emerald-400">
                    PROACTIVE EXECUTIVE POINT-OF-VIEW · ACCOUNT PLAN v{run.version}
                  </div>
                  <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-white">{current.title}</h2>
                  <p className="text-sm text-slate-300">{current.subtitle}</p>
                  <div className="space-y-2.5 pt-2">
                    {current.bullets.map((b, i) => (
                      <div key={i} className="flex items-start gap-2.5 text-xs sm:text-sm text-slate-300">
                        <span className="mt-1 text-emerald-400">▸</span>
                        <span>{b}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="lg:col-span-4 space-y-3">
                  {(coverKpis.length > 0
                    ? coverKpis
                    : [{ label: current.key_metric_label, value: current.key_metric_value }]
                  ).map((k, i) => (
                    <div
                      key={i}
                      className={`rounded-2xl border p-4 ${
                        i === 0 ? "border-emerald-500/60 bg-[#1E293B]" : "border-slate-700 bg-[#1E293B]/60"
                      }`}
                    >
                      <div className="text-[10px] font-bold uppercase tracking-wider text-emerald-400">{k.label}</div>
                      <div className="mt-1 text-xl font-bold text-white">{k.value}</div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <>
                {/* Standard Consulting Slide Header */}
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between border-b border-[var(--border-subtle)] pb-4">
                  <div>
                    <div className="text-[10px] font-bold uppercase tracking-widest text-emerald-500">
                      SLIDE 0{current.slide_number} / 0{slides.length} · {current.layout.replace("_", " ")}
                    </div>
                    <h2 className="mt-1 text-xl sm:text-2xl font-bold tracking-tight">{current.title}</h2>
                    <p className="mt-0.5 text-xs text-[var(--text-muted)]">{current.subtitle}</p>
                  </div>
                  {current.key_metric_value && (
                    <div className="shrink-0 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-right">
                      <div className="text-[9px] font-bold uppercase text-emerald-500">{current.key_metric_label}</div>
                      <div className="text-base font-bold">{current.key_metric_value}</div>
                    </div>
                  )}
                </div>

                {/* SLIDE 2: 2x2 SIGNAL INTELLIGENCE GRID */}
                {current.layout === "signals" && (
                  <div className="my-5 space-y-4">
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      {signalCards.slice(0, 4).map((c) => (
                        <div
                          key={c.id}
                          className="rounded-xl border border-[var(--border-subtle)] border-l-4 border-l-emerald-500 bg-[var(--bg-app)] p-4"
                        >
                          <div className="flex items-center justify-between text-[10px] font-bold">
                            <button
                              onClick={() => onInspectEvidence(c.id)}
                              className="font-mono text-emerald-500 hover:underline"
                            >
                              [{c.id}] · {c.badge}
                            </button>
                            <span className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 uppercase text-[var(--text-muted)]">
                              {c.category}
                            </span>
                          </div>
                          <div className="mt-1.5 text-xs font-semibold">{c.title}</div>
                          <p className="mt-1 text-[11px] leading-relaxed text-[var(--text-secondary)]">{c.excerpt}</p>
                        </div>
                      ))}
                    </div>
                    <div className="rounded-xl bg-[#0F172A] px-4 py-2.5 text-xs font-medium text-emerald-400">
                      SO WHAT? Setiap sinyal mengarah pada kebutuhan konsolidasi arsitektur yang lebih gesit, patuh regulasi, &amp; terprediksi dalam OpEx.
                    </div>
                  </div>
                )}

                {/* SLIDE 3: BEFORE VS AFTER IMPACT COMPARISON */}
                {current.layout === "pain_coi" && (
                  <div className="my-5 grid grid-cols-1 gap-4 lg:grid-cols-11 items-stretch">
                    <div className="lg:col-span-5 rounded-2xl border border-rose-500/40 bg-rose-500/5 p-5 space-y-3">
                      <div className="text-xs font-bold uppercase text-rose-400">
                        Status Quo · Cost of Inaction ({current.key_metric_value})
                      </div>
                      {beforeItems.map((it, i) => (
                        <div key={i} className="flex items-start gap-2.5 text-xs text-[var(--text-secondary)]">
                          <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                          <span>{it}</span>
                        </div>
                      ))}
                    </div>
                    <div className="hidden lg:flex lg:col-span-1 items-center justify-center">
                      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-500 text-white">
                        <ArrowRight className="h-5 w-5" />
                      </div>
                    </div>
                    <div className="lg:col-span-5 rounded-2xl border border-emerald-500/40 bg-emerald-500/5 p-5 space-y-3">
                      <div className="text-xs font-bold uppercase text-emerald-500">
                        Target Architecture · Measurable Value
                      </div>
                      {afterItems.map((it, i) => (
                        <div key={i} className="flex items-start gap-2.5 text-xs text-[var(--text-secondary)]">
                          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                          <span>{it}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* SLIDE 4: MULTI-COLUMN ARCHITECTURE CARDS */}
                {current.layout === "architecture" && (
                  <div className="my-5 space-y-3">
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-4">
                      {archCols.map((c, i) => (
                        <div
                          key={i}
                          className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] overflow-hidden flex flex-col"
                        >
                          <div className="bg-[#0F172A] px-3 py-2 text-center">
                            <div className="text-[10px] font-bold uppercase text-emerald-400">{c.treatment}</div>
                            <div className="text-[9px] text-slate-300">{c.phase}</div>
                          </div>
                          <div className="p-3.5 space-y-2 flex-1">
                            <div className="text-xs font-semibold leading-snug">{c.solution}</div>
                            <div className="text-sm font-bold text-emerald-500">{c.value_str}</div>
                            <div className="font-mono text-[10px] text-[var(--text-muted)]">
                              {c.sku} · {c.billing}
                            </div>
                            <p className="text-[11px] text-[var(--text-secondary)]">{c.rationale}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                    <div className="rounded-xl bg-[#0F172A] px-4 py-2 text-center text-[11px] font-semibold text-emerald-400">
                      UNIFIED GOVERNANCE: Single MSA · End-to-End SLA 99.95%+ · 24x7 Local Engineer Support · 100% Rupiah Billing
                    </div>
                  </div>
                )}

                {/* SLIDE 5: KPI STRIP + COMMERCIAL BREAKDOWN + CHART */}
                {current.layout === "commercial" && (
                  <div className="my-5 space-y-4">
                    {kpiStrip.length > 0 && (
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                        {kpiStrip.map((k, i) => (
                          <div
                            key={i}
                            className={`rounded-xl border p-3.5 ${
                              i === 0
                                ? "border-emerald-500/40 bg-[#0F172A] text-white"
                                : "border-[var(--border-subtle)] bg-[var(--bg-app)]"
                            }`}
                          >
                            <div className="text-[10px] font-bold uppercase text-emerald-500">{k.label}</div>
                            <div className="mt-1 text-lg font-bold">{k.value}</div>
                          </div>
                        ))}
                      </div>
                    )}
                    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                      <div className="lg:col-span-6 space-y-2.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4">
                        {current.bullets.map((b, i) => (
                          <div key={i} className="flex items-start gap-2 text-xs">
                            <span className="mt-1 text-emerald-500">▸</span>
                            <span>{b}</span>
                          </div>
                        ))}
                      </div>
                      <div className="lg:col-span-6 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4">
                        <div className="h-52 w-full">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={chartBars} margin={{ top: 8, right: 8, left: -12, bottom: 4 }}>
                              <XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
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
                                {chartBars.map((_, bi) => (
                                  <Cell key={bi} fill={CHART_COLORS[bi % CHART_COLORS.length]} />
                                ))}
                              </Bar>
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {/* SLIDE 6: TWO-COLUMN COMPETITOR BATTLECARD + DEFENSE STRIP */}
                {current.layout === "battlecard" && (
                  <div className="my-5 space-y-3">
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                      <div className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-4 space-y-2">
                        <div className="text-[11px] font-bold uppercase text-rose-400">
                          Limitations of {String(vd.incumbent_name || "Incumbent")}
                        </div>
                        {incGaps.map((g, i) => (
                          <div key={i} className="text-xs text-[var(--text-secondary)]">• {g}</div>
                        ))}
                      </div>
                      <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 space-y-2">
                        <div className="text-[11px] font-bold uppercase text-emerald-500">
                          Our Differentiation &amp; Displacement Advantage
                        </div>
                        {ourAdvs.map((a, i) => (
                          <div key={i} className="text-xs text-[var(--text-secondary)]">✓ {a}</div>
                        ))}
                      </div>
                    </div>
                    <div className="grid grid-cols-1 gap-2.5 md:grid-cols-3">
                      {defenses.map((d, i) => (
                        <div key={i} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 text-xs">
                          <div className="text-[10px] font-bold uppercase text-blue-400">{d.persona} Defense</div>
                          <p className="mt-1 text-[11px] text-[var(--text-secondary)]">{d.defense}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* SLIDE 7: 3-PHASE HORIZONTAL 30-60-90 TIMELINE */}
                {current.layout === "roadmap" && (
                  <div className="my-5 space-y-4">
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                      {roadmapPhases.map((m, i) => (
                        <div key={i} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] overflow-hidden">
                          <div
                            className={`px-3 py-2 text-center text-xs font-bold uppercase text-white ${
                              i === 0 ? "bg-emerald-600" : i === 1 ? "bg-blue-600" : "bg-[#0F172A]"
                            }`}
                          >
                            {m.phase}
                          </div>
                          <div className="p-4 space-y-2 text-xs">
                            <div className="font-semibold">{m.milestone}</div>
                            <div className="text-[11px] font-medium text-emerald-500">Owner: {m.owner}</div>
                            <p className="text-[11px] text-[var(--text-secondary)]">{m.deliverable}</p>
                            <div className="rounded-lg bg-blue-500/10 px-2.5 py-1.5 text-[11px] font-medium text-blue-400">
                              KPI: {m.success_kpi}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                    <div className="rounded-xl bg-[#0F172A] px-4 py-2.5 text-center text-xs font-semibold text-emerald-400">
                      NEXT STEP: Sepakati 25-Min Technical Discovery Workshop Minggu Depan untuk Memulai 30-Day Zero-Risk Pilot
                    </div>
                  </div>
                )}
              </>
            )}

            {/* Slide Footer */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-700/30 pt-3 text-[11px]">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className={isCover ? "text-slate-400" : "text-[var(--text-muted)]"}>Verified Sources:</span>
                {current.evidence_refs.map((eid) => (
                  <button
                    key={eid}
                    onClick={() => onInspectEvidence(eid)}
                    className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-500 hover:bg-emerald-500 hover:text-white"
                  >
                    <BookmarkCheck className="h-3 w-3" /> {eid}
                  </button>
                ))}
              </div>
              <span className={isCover ? "text-slate-500" : "text-[var(--text-muted)]"}>
                {companyName} · Slide {current.slide_number}/{slides.length}
              </span>
            </div>
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Slide Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setIdx((i) => Math.max(0, i - 1))}
            disabled={idx === 0}
            className="inline-flex items-center gap-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium disabled:opacity-40 hover:border-emerald-500"
          >
            <ChevronLeft className="h-4 w-4" /> Prev
          </button>
          <button
            onClick={() => setIdx((i) => Math.min(slides.length - 1, i + 1))}
            disabled={idx === slides.length - 1}
            className="inline-flex items-center gap-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium disabled:opacity-40 hover:border-emerald-500"
          >
            Next <ChevronRight className="h-4 w-4" />
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {slides.map((s, i) => (
            <button
              key={s.slide_number}
              onClick={() => setIdx(i)}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                i === idx
                  ? "bg-emerald-500 text-white"
                  : "border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              }`}
            >
              0{s.slide_number}
            </button>
          ))}
        </div>
      </div>

      {showNotes && current.speaker_notes && (
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-500">
            C-Level Presenter Talk Track · Slide 0{current.slide_number}
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-secondary)]">{current.speaker_notes}</p>
        </div>
      )}
    </div>
  );
}
