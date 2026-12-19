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
} from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import type { AgentRunState, PitchSlide } from "@/lib/types";

interface LivePitchDeckPreviewProps {
  companyName: string;
  run: AgentRunState;
  onDownloadPptx: () => void;
  onInspectEvidence: (evidenceId: string) => void;
}

const CHART_COLORS = ["#10B981", "#0EA5E9", "#6366F1", "#F59E0B", "#EC4899"];

export default function LivePitchDeckPreview({
  companyName,
  run,
  onDownloadPptx,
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
        <p className="mt-1 text-xs text-[var(--text-muted)]">Run the LangGraph agent to synthesize the 7-slide Executive POV Deck.</p>
      </div>
    );
  }

  const current = slides[Math.min(idx, slides.length - 1)];
  const isCover = current.slide_number === 1;
  const chartBars =
    (current.visual_data?.chart_bars as Array<{ label: string; value: number; unit: string; billing: string }> | undefined) ||
    [];

  return (
    <div className="space-y-4">
      {/* Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold">Proactive Executive POV Pitching Deck (16:9)</h3>
          <p className="text-xs text-[var(--text-muted)]">
            Run v{run.version} · Click any Evidence Badge `[E1]` to verify source citations before C-Level pitching.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowNotes((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition ${
              showNotes
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-500"
                : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)]"
            }`}
          >
            <MessageSquareText className="h-3.5 w-3.5" />
            Speaker Notes
          </button>
          <button
            onClick={onDownloadPptx}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-600"
          >
            <Download className="h-3.5 w-3.5" />
            Download .pptx (7 Slides)
          </button>
        </div>
      </div>

      {/* Interactive 16:9 Slide Canvas */}
      <div className="overflow-hidden rounded-2xl border border-[var(--border-subtle)] shadow-xl">
        <div className="h-1.5 w-full bg-emerald-500" />
        <AnimatePresence mode="wait">
          <motion.div
            key={current.slide_number}
            initial={{ opacity: 0, x: 14 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -14 }}
            transition={{ duration: 0.2 }}
            className={`min-h-[420px] p-6 sm:p-8 flex flex-col justify-between ${
              isCover
                ? "bg-[#121619] text-slate-50"
                : "bg-[var(--bg-surface)] text-[var(--text-primary)]"
            }`}
          >
            {/* Slide Header */}
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
              <div className="max-w-3xl">
                <div className="text-[11px] font-bold uppercase tracking-widest text-emerald-500">
                  {isCover
                    ? `ACCOUNTPILOT · PROACTIVE EXECUTIVE POV · RUN v${run.version}`
                    : `SLIDE 0${current.slide_number} / 0${slides.length} · ${current.layout.replace("_", " ").toUpperCase()}`}
                </div>
                <h2 className={`mt-2 font-bold tracking-tight ${isCover ? "text-2xl sm:text-3xl" : "text-xl sm:text-2xl"}`}>
                  {current.title}
                </h2>
                <p className={`mt-1.5 text-sm ${isCover ? "text-slate-400" : "text-[var(--text-muted)]"}`}>
                  {current.subtitle}
                </p>
              </div>

              {current.key_metric_value && (
                <div
                  className={`shrink-0 rounded-2xl border px-4 py-3 text-right ${
                    isCover
                      ? "border-emerald-500/40 bg-[#1C2228]"
                      : "border-emerald-500/30 bg-emerald-500/10"
                  }`}
                >
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-emerald-500">
                    {current.key_metric_label}
                  </div>
                  <div className={`mt-0.5 text-lg font-bold ${isCover ? "text-white" : "text-[var(--text-primary)]"}`}>
                    {current.key_metric_value}
                  </div>
                </div>
              )}
            </div>

            {/* Slide Body */}
            <div className={`my-6 grid gap-5 ${chartBars.length > 0 ? "grid-cols-1 lg:grid-cols-12" : "grid-cols-1"}`}>
              <div
                className={`space-y-3 rounded-2xl border p-5 ${
                  chartBars.length > 0 ? "lg:col-span-6" : ""
                } ${
                  isCover
                    ? "border-slate-800 bg-[#1C2228]/80"
                    : "border-[var(--border-subtle)] bg-[var(--bg-app)]"
                }`}
              >
                {current.bullets.map((b, i) => (
                  <div key={i} className="flex items-start gap-3 text-sm leading-relaxed">
                    <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-emerald-500" />
                    <span>{b}</span>
                  </div>
                ))}
              </div>

              {chartBars.length > 0 && (
                <div className="lg:col-span-6 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-5">
                  <div className="mb-3 text-xs font-semibold text-[var(--text-secondary)]">
                    Indicative 3-Year Opportunity by Treatment ({chartBars[0]?.unit})
                  </div>
                  <div className="h-56 w-full">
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
              )}
            </div>

            {/* Footer with clickable Evidence Citations */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-700/30 pt-3 text-[11px]">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className={isCover ? "text-slate-400" : "text-[var(--text-muted)]"}>Verified Sources:</span>
                {current.evidence_refs.length > 0 ? (
                  current.evidence_refs.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => onInspectEvidence(eid)}
                      className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-500 transition hover:bg-emerald-500 hover:text-white"
                    >
                      <BookmarkCheck className="h-3 w-3" /> {eid}
                    </button>
                  ))
                ) : (
                  <span className="text-[var(--text-muted)]">Account Strategy Baseline</span>
                )}
              </div>
              <span className={isCover ? "text-slate-500" : "text-[var(--text-muted)]"}>
                {companyName} · Slide {current.slide_number}/{slides.length}
              </span>
            </div>
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Navigation & Slide Filmstrip */}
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

      {/* Expandable C-Level Speaker Notes */}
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
