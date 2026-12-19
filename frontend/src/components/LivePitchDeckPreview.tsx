"use client";

import React, { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Download,
  MessageSquare,
} from "lucide-react";
import type { AgentRunState, AudienceMode, KycProfile, PitchSlide } from "@/lib/types";

interface LivePitchDeckPreviewProps {
  companyName: string;
  slides: PitchSlide[];
  evidenceMap: AgentRunState["evidence_map"];
  kycProfile?: KycProfile | null;
  audience: AudienceMode;
  onAudienceChange: (mode: AudienceMode) => void;
  onDownloadPptx: () => void;
}

const SLIDE_LABELS: Record<string, string> = {
  cover: "Cover",
  kyc: "Company KYC",
  signals: "Signals",
  pain_coi: "Impact",
  architecture: "Solution",
  commercial: "Pricing",
  battlecard: "Edge",
  roadmap: "90-Day Plan",
};

export default function LivePitchDeckPreview({
  companyName,
  slides,
  evidenceMap,
  kycProfile,
  audience,
  onAudienceChange,
  onDownloadPptx,
}: LivePitchDeckPreviewProps) {
  const [index, setIndex] = useState(0);
  const [selectedEvidence, setSelectedEvidence] = useState<string | null>(null);
  const [showNotes, setShowNotes] = useState(false);

  if (!slides || slides.length === 0) return null;

  const safeIdx = Math.min(index, slides.length - 1);
  const slide = slides[safeIdx];
  const vd = (slide.visual_data || {}) as Record<string, unknown>;
  const activeEv = selectedEvidence ? evidenceMap[selectedEvidence] : null;

  const viewKey = audience === "internal" ? "internal_view" : "client_view";
  const viewOverride = (vd[viewKey] || {}) as Record<string, string>;
  const displayTitle = viewOverride.title || slide.title;
  const displaySubtitle = viewOverride.subtitle || slide.subtitle;

  const renderSlideBody = () => {
    if (slide.layout === "cover") {
      const kpis = (vd.cover_kpis as Array<{ label: string; value: string }>) || [
        { label: slide.key_metric_label, value: slide.key_metric_value },
      ];
      return (
        <div className="flex h-full flex-col justify-between bg-[#0F172A] p-8 text-white">
          <div className="flex items-center justify-between text-[11.5px] text-slate-400">
            <span>Executive Pitch Deck</span>
            <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-emerald-400">
              {audience === "client" ? "Client version" : "Internal review"}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-8 py-4 md:grid-cols-12">
            <div className="flex flex-col justify-center md:col-span-8">
              <h3 className="text-[24px] font-semibold leading-tight tracking-[-0.02em] text-white sm:text-[30px]">
                {slide.title}
              </h3>
              <p className="mt-2.5 text-[14px] text-slate-300">{slide.subtitle}</p>
              <div className="mt-5 space-y-2 border-l-2 border-emerald-400 pl-4 text-[12.5px] leading-relaxed text-slate-300">
                {slide.bullets.slice(0, 2).map((b, i) => (
                  <p key={i}>{b}</p>
                ))}
              </div>
            </div>

            <div className="flex flex-col justify-center gap-3 md:col-span-4">
              {kpis.slice(0, 3).map((k, i) => (
                <div
                  key={i}
                  className={`rounded-xl border p-3.5 ${
                    i === 0 ? "border-emerald-500/40 bg-emerald-500/10" : "border-white/10 bg-white/5"
                  }`}
                >
                  <div className="text-[11px] text-slate-400">{k.label}</div>
                  <div
                    className={`mt-0.5 tabular-nums text-[20px] font-semibold ${
                      i === 0 ? "text-emerald-400" : "text-white"
                    }`}
                  >
                    {k.value}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between border-t border-white/10 pt-3 text-[11px] text-slate-400">
            <span>{companyName}</span>
            <span className="font-mono">01 / 0{slides.length}</span>
          </div>
        </div>
      );
    }

    if (slide.layout === "kyc") {
      const kyc = ((vd.kyc as KycProfile | undefined) || kycProfile || {}) as Partial<KycProfile>;
      const col3Rows =
        audience === "internal"
          ? [
              ["Credit risk", kyc.kyc_credit_risk || "Low Risk"],
              ["Annual IT spend", kyc.estimated_it_spend_tier || "—"],
              ["Payment terms", kyc.recommended_payment_terms || "Net 30–45 Days"],
              ["Budget cycle", kyc.capex_cycle || "Q3–Q4 RKAP"],
            ]
          : [
              ["Planning cycle", kyc.capex_cycle || "Annual roadmap"],
              ["Compliance", (kyc.regulatory_mandates || [])[0] || "UU PDP & ISO 27001"],
              ["Billing model", "100% IDR OpEx"],
              ["Governance", "Single-SLA MSA"],
            ];

      return (
        <div className="flex h-full flex-col justify-between gap-3">
          <div className="grid flex-1 grid-cols-1 gap-3 md:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-[12px] font-semibold text-slate-900">Company profile</div>
              <dl className="mt-3 space-y-2.5 text-[11.5px]">
                <div>
                  <dt className="text-slate-500">Entity</dt>
                  <dd className="font-medium text-slate-900">{kyc.legal_entity || companyName}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Ownership</dt>
                  <dd className="text-slate-700">{kyc.ownership_status || "Enterprise"}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Headquarters</dt>
                  <dd className="text-slate-700">{kyc.headquarters || "Jakarta"}</dd>
                </div>
              </dl>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-[12px] font-semibold text-slate-900">Scale &amp; stack</div>
              <dl className="mt-3 space-y-2.5 text-[11.5px]">
                <div>
                  <dt className="text-slate-500">Operations</dt>
                  <dd className="font-medium text-slate-900">{kyc.operational_scale || "Multi-site"}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Coverage</dt>
                  <dd className="text-slate-700">{kyc.geographic_footprint || "National"}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Current stack</dt>
                  <dd className="mt-1 flex flex-wrap gap-1">
                    {(kyc.installed_tech_stack || []).slice(0, 4).map((t, i) => (
                      <span key={i} className="rounded-md bg-slate-100 px-2 py-0.5 text-[10.5px] text-slate-700">
                        {t}
                      </span>
                    ))}
                  </dd>
                </div>
              </dl>
            </div>

            <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4">
              <div className="text-[12px] font-semibold text-emerald-800">
                {audience === "internal" ? "Deal Desk KYC" : "Strategic Fit"}
              </div>
              <dl className="mt-3 space-y-2.5 text-[11.5px]">
                {col3Rows.map(([k, v]) => (
                  <div key={k}>
                    <dt className="text-slate-500">{k}</dt>
                    <dd className="font-medium text-slate-900">{v}</dd>
                  </div>
                ))}
              </dl>
            </div>
          </div>

          <div className="rounded-lg bg-slate-900 px-4 py-2 text-[11.5px] text-slate-100">
            <span className="font-medium text-emerald-400">
              {audience === "internal" ? "Deal Desk:" : "Focus:"}
            </span>{" "}
            {viewOverride.footer_note || kyc.npwp_nib_compliance_note || "Verified profile."}
          </div>
        </div>
      );
    }

    if (slide.layout === "signals") {
      const cards =
        (vd.signal_cards as Array<{ id: string; badge: string; category: string; title: string; excerpt: string }>) ||
        [];
      return (
        <div className="grid h-full grid-cols-1 gap-3 sm:grid-cols-2">
          {cards.slice(0, 4).map((c) => (
            <div key={c.id} className="rounded-xl border border-slate-200 bg-white p-4">
              <button
                type="button"
                onClick={() => setSelectedEvidence(c.id)}
                className="font-mono text-[11px] font-medium text-emerald-700 hover:underline"
              >
                [{c.id}] · {c.badge}
              </button>
              <div className="mt-1.5 line-clamp-2 text-[13px] font-semibold text-slate-900">{c.title}</div>
              <p className="mt-1 line-clamp-3 text-[11.5px] leading-relaxed text-slate-600">{c.excerpt}</p>
            </div>
          ))}
        </div>
      );
    }

    if (slide.layout === "pain_coi") {
      const before = (vd.before_items as string[]) || slide.bullets.slice(0, 3);
      const after = (vd.after_items as string[]) || slide.bullets.slice(1, 4);
      return (
        <div className="grid h-full grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-rose-200 bg-rose-50/50 p-5">
            <div className="flex items-center justify-between">
              <span className="text-[13px] font-semibold text-rose-800">Today · Cost of Inaction</span>
              <span className="tabular-nums font-mono text-[13px] font-semibold text-rose-700">
                {slide.key_metric_value}
              </span>
            </div>
            <ul className="mt-4 space-y-3 text-[12px] leading-relaxed text-slate-700">
              {before.map((item, i) => (
                <li key={i}>• {item}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-5">
            <div className="flex items-center justify-between">
              <span className="text-[13px] font-semibold text-emerald-800">Target State</span>
              <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10.5px] font-medium text-white">
                Single-SLA
              </span>
            </div>
            <ul className="mt-4 space-y-3 text-[12px] leading-relaxed text-slate-800">
              {after.map((item, i) => (
                <li key={i}>✓ {item}</li>
              ))}
            </ul>
          </div>
        </div>
      );
    }

    if (slide.layout === "architecture") {
      const cols =
        (vd.architecture_columns as Array<{
          phase: string;
          treatment: string;
          solution: string;
          sku: string;
          billing: string;
          value_str: string;
          rationale: string;
        }>) || [];
      return (
        <div className="grid h-full grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {cols.map((c, i) => (
            <div key={i} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4">
              <div>
                <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                  {c.treatment}
                </span>
                <div className="mt-2.5 text-[12.5px] font-semibold leading-snug text-slate-900">{c.solution}</div>
                <p className="mt-1.5 line-clamp-3 text-[11px] text-slate-600">{c.rationale}</p>
              </div>
              <div className="mt-3 border-t border-slate-100 pt-2">
                <div className="tabular-nums text-[14px] font-semibold text-slate-900">{c.value_str}</div>
                <div className="truncate font-mono text-[10px] text-slate-500">{c.billing}</div>
              </div>
            </div>
          ))}
        </div>
      );
    }

    if (slide.layout === "commercial") {
      const kpis = (vd.kpi_strip as Array<{ label: string; value: string }>) || [];
      const bars = (vd.chart_bars as Array<{ label: string; value: number; unit: string }>) || [];
      const maxVal = Math.max(...bars.map((b) => b.value), 1);
      return (
        <div className="flex h-full flex-col gap-3">
          <div className="grid grid-cols-3 gap-3">
            {kpis.slice(0, 3).map((k, i) => (
              <div
                key={i}
                className={`rounded-xl border p-3.5 ${
                  i === 0 ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 bg-white"
                }`}
              >
                <div className={`text-[11px] ${i === 0 ? "text-slate-400" : "text-slate-500"}`}>{k.label}</div>
                <div
                  className={`mt-0.5 tabular-nums text-[17px] font-semibold ${
                    i === 0 ? "text-emerald-400" : "text-slate-900"
                  }`}
                >
                  {k.value}
                </div>
              </div>
            ))}
          </div>
          <div className="grid flex-1 grid-cols-1 gap-3 md:grid-cols-12">
            <div className="rounded-xl border border-slate-200 bg-white p-4 md:col-span-6">
              <div className="text-[12px] font-semibold text-slate-900">Breakdown (36 months)</div>
              <ul className="mt-3 space-y-2 text-[11.5px] text-slate-700">
                {slide.bullets.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>
            </div>
            <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 md:col-span-6">
              <div className="text-[12px] font-semibold text-slate-900">Mix ({bars[0]?.unit || "Miliar IDR"})</div>
              <div className="mt-3 space-y-3">
                {bars.map((b, i) => (
                  <div key={i}>
                    <div className="mb-1 flex justify-between text-[11.5px]">
                      <span className="font-medium text-slate-800">{b.label}</span>
                      <span className="tabular-nums font-mono font-semibold text-slate-900">{b.value}</span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-emerald-500"
                        style={{ width: `${Math.max(10, (b.value / maxVal) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      );
    }

    if (slide.layout === "battlecard") {
      const gaps = (vd.incumbent_gaps as string[]) || [];
      const advs = (vd.our_advantages as string[]) || [];
      const defs = (vd.defenses as Array<{ persona: string; defense: string }>) || [];
      return (
        <div className="flex h-full flex-col gap-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-[12px] font-semibold text-slate-900">
                {audience === "internal" ? "Incumbent gaps" : "Legacy constraints"}
              </div>
              <ul className="mt-2 space-y-1.5 text-[11.5px] text-slate-600">
                {gaps.slice(0, 3).map((g, i) => (
                  <li key={i}>• {g}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4">
              <div className="text-[12px] font-semibold text-emerald-800">Our advantage</div>
              <ul className="mt-2 space-y-1.5 text-[11.5px] text-slate-800">
                {advs.slice(0, 3).map((a, i) => (
                  <li key={i}>✓ {a}</li>
                ))}
              </ul>
            </div>
          </div>
          <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-3">
            {defs.slice(0, 3).map((d, i) => (
              <div key={i} className="rounded-xl border border-slate-200 bg-white p-3.5">
                <div className="text-[11px] font-semibold text-emerald-700">{d.persona}</div>
                <p className="mt-1 line-clamp-3 text-[11px] text-slate-600">{d.defense}</p>
              </div>
            ))}
          </div>
        </div>
      );
    }

    const phases =
      (vd.roadmap_phases as Array<{
        phase: string;
        milestone: string;
        owner: string;
        deliverable: string;
        success_kpi: string;
      }>) || [];
    return (
      <div className="grid h-full grid-cols-1 gap-3 sm:grid-cols-3">
        {phases.slice(0, 3).map((m, i) => (
          <div key={i} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4">
            <div>
              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-emerald-700">
                {m.phase}
              </span>
              <div className="mt-2 text-[13.5px] font-semibold text-slate-900">{m.milestone}</div>
              <div className="mt-0.5 text-[11px] text-slate-500">{m.owner}</div>
              <p className="mt-2.5 text-[11.5px] leading-relaxed text-slate-600">{m.deliverable}</p>
            </div>
            <div className="mt-3 border-t border-slate-100 pt-2 text-[11px] font-medium text-emerald-700">
              KPI: {m.success_kpi}
            </div>
          </div>
        ))}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      {/* Studio Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center rounded-lg bg-[var(--bg-subtle)] p-1 text-[12.5px]">
          <button
            type="button"
            onClick={() => onAudienceChange("client")}
            className={`rounded-md px-3 py-1 font-medium transition-all ${
              audience === "client"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-muted)]"
            }`}
          >
            Client pitch
          </button>
          <button
            type="button"
            onClick={() => onAudienceChange("internal")}
            className={`rounded-md px-3 py-1 font-medium transition-all ${
              audience === "internal"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-muted)]"
            }`}
          >
            Internal review
          </button>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setIndex((i) => Math.max(0, i - 1));
              setSelectedEvidence(null);
            }}
            disabled={safeIdx === 0}
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] disabled:opacity-35"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <span className="min-w-[42px] text-center tabular-nums font-mono text-[12.5px] font-medium">
            {safeIdx + 1} / {slides.length}
          </span>
          <button
            type="button"
            onClick={() => {
              setIndex((i) => Math.min(slides.length - 1, i + 1));
              setSelectedEvidence(null);
            }}
            disabled={safeIdx === slides.length - 1}
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] disabled:opacity-35"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={onDownloadPptx}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#10B981] px-3.5 text-[12.5px] font-medium text-white shadow-xs hover:bg-[#059669]"
          >
            <Download className="h-3.5 w-3.5" />
            Export .pptx
          </button>
        </div>
      </div>

      {/* Filmstrip + Floating 16:9 Stage */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="flex gap-1.5 overflow-x-auto pb-1 xl:col-span-3 xl:flex-col xl:overflow-visible">
          {slides.map((s, i) => {
            const active = i === safeIdx;
            return (
              <button
                key={s.slide_number}
                type="button"
                onClick={() => {
                  setIndex(i);
                  setSelectedEvidence(null);
                }}
                className={`flex shrink-0 items-center gap-2.5 rounded-xl border px-3 py-2.5 text-left transition-all xl:w-full ${
                  active
                    ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-strong)]"
                    : "border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:border-[var(--border-strong)]"
                }`}
              >
                <span className="tabular-nums font-mono text-[11.5px] font-semibold">0{s.slide_number}</span>
                <span className="truncate text-[12.5px] font-medium">
                  {SLIDE_LABELS[s.layout] || s.layout}
                </span>
              </button>
            );
          })}
        </div>

        <div className="xl:col-span-9">
          <div className="overflow-hidden rounded-2xl border border-[var(--border-strong)] bg-white shadow-md">
            <div className="aspect-[16/9] w-full overflow-hidden">
              {slide.layout === "cover" ? (
                renderSlideBody()
              ) : (
                <div className="flex h-full flex-col justify-between bg-[#F8FAFC] p-6 text-slate-900">
                  <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-3">
                    <div className="min-w-0">
                      <div className="font-mono text-[11px] font-semibold text-emerald-700">
                        0{slide.slide_number} · {SLIDE_LABELS[slide.layout] || slide.layout}
                      </div>
                      <h3 className="mt-0.5 truncate text-[18px] font-semibold tracking-[-0.015em] text-slate-900">
                        {displayTitle}
                      </h3>
                    </div>
                    {slide.key_metric_value && (
                      <div className="shrink-0 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-right">
                        <div className="text-[10px] text-slate-500">{slide.key_metric_label}</div>
                        <div className="tabular-nums text-[14px] font-semibold text-emerald-700">
                          {slide.key_metric_value}
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="min-h-0 flex-1 overflow-y-auto py-4">{renderSlideBody()}</div>

                  <div className="flex items-center justify-between border-t border-slate-200 pt-2 text-[11px] text-slate-500">
                    <div className="flex items-center gap-1.5">
                      <span>{companyName}</span>
                      {slide.evidence_refs.map((ref) => (
                        <button
                          key={ref}
                          type="button"
                          onClick={() => setSelectedEvidence(selectedEvidence === ref ? null : ref)}
                          className={`rounded-md border px-1.5 py-0.5 font-mono text-[10px] ${
                            selectedEvidence === ref
                              ? "border-emerald-600 bg-emerald-600 text-white"
                              : "border-slate-200 bg-white text-slate-600 hover:border-slate-400"
                          }`}
                        >
                          {ref}
                        </button>
                      ))}
                    </div>
                    <span className="tabular-nums font-mono">
                      0{slide.slide_number} / 0{slides.length}
                    </span>
                  </div>
                </div>
              )}
            </div>
          </div>

          {activeEv && (
            <div className="surface-card mt-3 flex items-start justify-between gap-3 px-4 py-3 text-[12.5px]">
              <div>
                <div className="font-semibold text-[var(--text-primary)]">
                  <span className="font-mono text-[var(--accent-strong)]">[{activeEv.id}]</span> {activeEv.title}
                </div>
                <p className="mt-0.5 text-[var(--text-secondary)]">{activeEv.excerpt}</p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedEvidence(null)}
                className="text-[12px] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                Close
              </button>
            </div>
          )}

          <div className="surface-card mt-3 overflow-hidden">
            <button
              type="button"
              onClick={() => setShowNotes((v) => !v)}
              className="flex w-full items-center justify-between px-4 py-2.5 text-[12.5px] font-medium text-[var(--text-secondary)]"
            >
              <span className="inline-flex items-center gap-2">
                <MessageSquare className="h-3.5 w-3.5" />
                Speaker notes
              </span>
              {showNotes ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
            {showNotes && (
              <div className="border-t border-[var(--border-hairline)] px-4 py-3 text-[13px] text-[var(--text-secondary)]">
                {slide.speaker_notes}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
