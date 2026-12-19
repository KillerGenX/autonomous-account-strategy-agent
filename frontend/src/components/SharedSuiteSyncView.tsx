"use client";

import React from "react";
import { Layers, Database, RefreshCw, BookOpen, Package, CheckCircle2 } from "lucide-react";
import type { SuiteSyncData } from "@/lib/types";
import { formatMoney } from "@/lib/api";

interface SharedSuiteSyncViewProps {
  syncData: SuiteSyncData | null;
  loading: boolean;
  onRefresh: () => void;
}

export default function SharedSuiteSyncView({ syncData, loading, onRefresh }: SharedSuiteSyncViewProps) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Shared Enterprise Suite Sync</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Cross-App Architecture: Live read-only bridge to App #1 (`enterprise-rfp-architect`) Rate Card &amp; RAG Knowledge Base via shared Supabase RLS (`enterprise-ai-suite`).
          </p>
        </div>
        <button
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-2 text-xs font-semibold hover:border-emerald-500 hover:text-emerald-500"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh Supabase Sync
        </button>
      </div>

      {/* Status Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-500">
                <Package className="h-4 w-4" />
              </div>
              <div>
                <div className="text-sm font-semibold">Shared Product Catalog (Rate Card)</div>
                <div className="text-xs text-[var(--text-muted)]">Table: `public.product_catalog`</div>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-500">
              <CheckCircle2 className="h-3 w-3" /> {syncData?.rate_card_source || "checking"}
            </span>
          </div>
          <div className="mt-4 text-2xl font-bold">{syncData?.rate_card_count ?? 0} Active SKUs</div>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Automatically referenced by Agent 2 (Solution Strategist) to size White-Space opportunities in IDR/USD per commercial treatment.
          </p>
        </div>

        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-500/15 text-blue-500">
                <BookOpen className="h-4 w-4" />
              </div>
              <div>
                <div className="text-sm font-semibold">Shared RAG Knowledge Base</div>
                <div className="text-xs text-[var(--text-muted)]">Table: `public.kb_documents`</div>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-blue-500/15 px-2.5 py-0.5 text-[11px] font-medium text-blue-500">
              <Database className="h-3 w-3" /> {syncData?.kb_source || "checking"}
            </span>
          </div>
          <div className="mt-4 text-2xl font-bold">{syncData?.kb_count ?? 0} Indexed Documents</div>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Reference architectures &amp; SLA playbooks uploaded in App #1 become verified citations inside Agent 1 &amp; Pitching Decks.
          </p>
        </div>
      </div>

      {/* Synced Rate Card Table */}
      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] overflow-hidden">
        <div className="flex items-center gap-2 border-b border-[var(--border-subtle)] px-5 py-3.5">
          <Layers className="h-4 w-4 text-emerald-500" />
          <h2 className="text-sm font-semibold">Synced Commercial Rate Card SKUs</h2>
        </div>
        {!syncData || syncData.rate_card.length === 0 ? (
          <div className="p-8 text-center text-xs text-[var(--text-muted)]">
            No personal Rate Card SKUs found in Supabase yet. Add your SKUs in App #1 (`enterprise-rfp-architect`) or try Public Demo Mode to see 5 sample commercial treatments.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] text-[11px] uppercase text-[var(--text-muted)]">
                <tr>
                  <th className="px-5 py-3">SKU &amp; Service</th>
                  <th className="px-4 py-3">Treatment</th>
                  <th className="px-4 py-3">Billing</th>
                  <th className="px-4 py-3">OTC (IDR)</th>
                  <th className="px-4 py-3">MRC / ARC (IDR)</th>
                  <th className="px-4 py-3">Target Margin</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {syncData.rate_card.map((sku) => (
                  <tr key={sku.service_id} className="hover:bg-[var(--bg-subtle)]/40">
                    <td className="px-5 py-3">
                      <div className="font-medium text-[var(--text-primary)]">{sku.name}</div>
                      <div className="font-mono text-[10px] text-[var(--text-muted)]">{sku.service_id} · {sku.uom}</div>
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded-md bg-emerald-500/10 px-2 py-0.5 font-medium text-emerald-500">
                        {sku.treatment}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono">{sku.billing_model}</td>
                    <td className="px-4 py-3">{formatMoney(sku.otc_idr, "IDR")}</td>
                    <td className="px-4 py-3">{formatMoney(sku.mrc_idr, "IDR")}</td>
                    <td className="px-4 py-3 font-semibold text-emerald-500">{sku.margin_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Synced KB Documents */}
      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
        <h2 className="mb-3 text-sm font-semibold">Synced RAG Knowledge Documents</h2>
        {!syncData || syncData.kb_documents.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">
            No documents indexed in `public.kb_documents` for this user yet.
          </p>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {syncData.kb_documents.map((doc) => (
              <div
                key={doc.doc_id}
                className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5 text-xs"
              >
                <div className="min-w-0">
                  <div className="truncate font-medium">{doc.filename}</div>
                  <div className="text-[11px] text-[var(--text-muted)]">
                    {doc.page_count} pages · {doc.chunk_count} chunks · {doc.embedding_mode}
                  </div>
                </div>
                <span className="rounded-md bg-blue-500/15 px-2 py-0.5 font-mono text-[10px] uppercase text-blue-500">
                  {doc.source_type}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
