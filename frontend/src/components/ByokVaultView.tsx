"use client";

import React, { useState } from "react";
import { KeyRound, ShieldCheck, Trash2, Save, Lock, Loader2 } from "lucide-react";
import type { VaultSummary } from "@/lib/types";

interface ByokVaultViewProps {
  vault: VaultSummary | null;
  isAuthenticated: boolean;
  onOpenAuth: () => void;
  onSave: (payload: Record<string, unknown>) => Promise<void>;
  onClear: () => Promise<void>;
}

export default function ByokVaultView({
  vault,
  isAuthenticated,
  onOpenAuth,
  onSave,
  onClear,
}: ByokVaultViewProps) {
  const [provider, setProvider] = useState<"gemini" | "openai">(vault?.default_provider || "gemini");
  const [geminiKey, setGeminiKey] = useState("");
  const [geminiModel, setGeminiModel] = useState(vault?.gemini_model || "gemini-2.5-flash");
  const [openaiKey, setOpenaiKey] = useState("");
  const [openaiModel, setOpenaiModel] = useState(vault?.openai_model || "gpt-4o-mini");
  const [openaiBaseUrl, setOpenaiBaseUrl] = useState(vault?.openai_base_url || "https://api.openai.com/v1");
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        default_provider: provider,
        gemini_model: geminiModel.trim(),
        openai_model: openaiModel.trim(),
        openai_base_url: openaiBaseUrl.trim(),
      };
      if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
      if (openaiKey.trim()) payload.openai_api_key = openaiKey.trim();
      await onSave(payload);
      setGeminiKey("");
      setOpenaiKey("");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Shared Encrypted BYOK Vault</h1>
        <p className="mt-1 text-sm text-[var(--text-muted)]">
          AES-256 Fernet encrypted personal LLM credentials synced across all Enterprise AI Suite apps (`public.user_credentials`).
        </p>
      </div>

      {!isAuthenticated ? (
        <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 p-6">
          <div className="flex items-start gap-3">
            <Lock className="mt-0.5 h-5 w-5 text-amber-500" />
            <div>
              <h3 className="text-sm font-semibold">Sign in required to save personal API keys</h3>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Public Demo Mode runs completely free using the Python Deterministic LangGraph engine (`Rp 0`). Sign in with Supabase Auth to store encrypted Gemini or OpenAI/OpenRouter keys for Live BYOK AI synthesis.
              </p>
              <button
                onClick={onOpenAuth}
                className="mt-4 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-600"
              >
                Sign In with Supabase Auth
              </button>
            </div>
          </div>
        </div>
      ) : (
        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-4">
            <div className="flex items-center gap-2 text-xs font-medium text-emerald-500">
              <ShieldCheck className="h-4 w-4" />
              Encrypted at rest · PII Guardrail active before every outbound LLM call
            </div>
            {(vault?.has_gemini_key || vault?.has_openai_key) && (
              <button
                type="button"
                onClick={onClear}
                className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 px-2.5 py-1 text-xs text-rose-500 hover:bg-rose-500/10"
              >
                <Trash2 className="h-3.5 w-3.5" /> Wipe Keys
              </button>
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]">Default Live LLM Provider</label>
            <div className="grid grid-cols-2 gap-2">
              {(["gemini", "openai"] as const).map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setProvider(p)}
                  className={`rounded-xl border px-4 py-2.5 text-xs font-semibold capitalize transition ${
                    provider === p
                      ? "border-emerald-500 bg-emerald-500/10 text-emerald-500"
                      : "border-[var(--border-subtle)] bg-[var(--bg-app)] text-[var(--text-muted)]"
                  }`}
                >
                  {p === "gemini" ? "Google Gemini API" : "OpenAI / OpenRouter / Custom"}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
                Gemini API Key{" "}
                {vault?.has_gemini_key && (
                  <span className="font-mono text-[11px] text-emerald-500">({vault.gemini_key_masked})</span>
                )}
              </label>
              <input
                type="password"
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                placeholder={vault?.has_gemini_key ? "Leave blank to keep stored key" : "AIza..."}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 font-mono text-xs focus:border-emerald-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Gemini Model</label>
              <input
                value={geminiModel}
                onChange={(e) => setGeminiModel(e.target.value)}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 font-mono text-xs focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
                OpenAI / Custom Key{" "}
                {vault?.has_openai_key && (
                  <span className="font-mono text-[11px] text-emerald-500">({vault.openai_key_masked})</span>
                )}
              </label>
              <input
                type="password"
                value={openaiKey}
                onChange={(e) => setOpenaiKey(e.target.value)}
                placeholder={vault?.has_openai_key ? "Leave blank to keep" : "sk-..."}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 font-mono text-xs focus:border-emerald-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Model</label>
              <input
                value={openaiModel}
                onChange={(e) => setOpenaiModel(e.target.value)}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 font-mono text-xs focus:border-emerald-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">Base URL</label>
              <input
                value={openaiBaseUrl}
                onChange={(e) => setOpenaiBaseUrl(e.target.value)}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 font-mono text-xs focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-600 disabled:opacity-60"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Encrypt &amp; Sync to Shared Vault
          </button>
        </form>
      )}
    </div>
  );
}
