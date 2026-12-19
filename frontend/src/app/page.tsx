"use client";

import React, { useCallback, useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Building2,
  Radar,
  Layers,
  KeyRound,
  Sun,
  Moon,
  LogIn,
  LogOut,
  PanelLeft,
  CheckCircle2,
  AlertCircle,
  Info,
  Zap,
} from "lucide-react";
import { getSupabaseClient } from "@/lib/supabase";
import { api } from "@/lib/api";
import type {
  AccountRecord,
  AgentRunState,
  AuditLogEntry,
  CurrencyCode,
  OutputLanguage,
  PortfolioMetrics,
  SignalItem,
  SuiteSyncData,
  ToastItem,
  VaultSummary,
  WebhookConfig,
} from "@/lib/types";
import AuthModal from "@/components/AuthModal";
import AccountsHubView from "@/components/AccountsHubView";
import AccountWorkspaceView from "@/components/AccountWorkspaceView";
import WatchlistWebhooksView from "@/components/WatchlistWebhooksView";
import SharedSuiteSyncView from "@/components/SharedSuiteSyncView";
import ByokVaultView from "@/components/ByokVaultView";

type NavSection = "accounts" | "webhooks" | "suite" | "vault";
type SidebarMode = "expanded" | "collapsed" | "hover";

export default function AccountPilotApp() {
  // Theme & Sidebar Shell
  const [darkMode, setDarkMode] = useState(true);
  const [sidebarMode, setSidebarMode] = useState<SidebarMode>("expanded");
  const [sidebarHovered, setSidebarHovered] = useState(false);
  const [sidebarMenuOpen, setSidebarMenuOpen] = useState(false);
  const [activeNav, setActiveNav] = useState<NavSection>("accounts");

  // Auth State
  const [authToken, setAuthToken] = useState<string | null>(null);
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);

  // Portfolio & Detail Data
  const [accounts, setAccounts] = useState<AccountRecord[]>([]);
  const [metrics, setMetrics] = useState<PortfolioMetrics>({
    total_accounts: 0,
    total_opportunity_idr: 0,
    avg_readiness_score: null,
    total_signals: 0,
    total_deltas: 0,
  });
  const [loadingAccounts, setLoadingAccounts] = useState(true);

  const [selectedAccountId, setSelectedAccountId] = useState<string | null>(null);
  const [detailAccount, setDetailAccount] = useState<AccountRecord | null>(null);
  const [detailSignals, setDetailSignals] = useState<SignalItem[]>([]);
  const [detailRuns, setDetailRuns] = useState<AgentRunState[]>([]);
  const [detailAudits, setDetailAudits] = useState<AuditLogEntry[]>([]);

  const [webhooks, setWebhooks] = useState<WebhookConfig[]>([]);
  const [globalAudits, setGlobalAudits] = useState<AuditLogEntry[]>([]);
  const [suiteSyncData, setSuiteSyncData] = useState<SuiteSyncData | null>(null);
  const [syncLoading, setSyncLoading] = useState(false);
  const [vault, setVault] = useState<VaultSummary | null>(null);

  // Global Animated Toasts
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const notify = useCallback((type: ToastItem["type"], message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev.slice(-3), { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  // Theme Toggle
  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) root.classList.add("dark");
    else root.classList.remove("dark");
  }, [darkMode]);

  // Supabase Session Listener
  useEffect(() => {
    const sb = getSupabaseClient();
    if (!sb) return;
    sb.auth.getSession().then(({ data }) => {
      if (data.session) {
        setAuthToken(data.session.access_token);
        setUserEmail(data.session.user.email || "authenticated");
      }
    });
    const {
      data: { subscription },
    } = sb.auth.onAuthStateChange((_evt, session) => {
      setAuthToken(session?.access_token || null);
      setUserEmail(session?.user?.email || null);
      setSelectedAccountId(null);
    });
    return () => subscription.unsubscribe();
  }, []);

  const loadPortfolio = useCallback(async () => {
    setLoadingAccounts(true);
    try {
      const [accRes, whRes, audRes, vaultRes] = await Promise.all([
        api.listAccounts(authToken),
        api.listWebhooks(authToken),
        api.listAuditLogs(undefined, authToken),
        api.getVault(authToken),
      ]);
      setAccounts(accRes.accounts);
      setMetrics(accRes.metrics);
      setWebhooks(whRes.webhooks);
      setGlobalAudits(audRes.audit_logs);
      setVault(vaultRes);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to reach AccountPilot backend");
    } finally {
      setLoadingAccounts(false);
    }
  }, [authToken, notify]);

  const loadSuiteSync = useCallback(async () => {
    setSyncLoading(true);
    try {
      const res = await api.suiteSync(authToken);
      setSuiteSyncData(res);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Suite sync failed");
    } finally {
      setSyncLoading(false);
    }
  }, [authToken, notify]);

  const loadAccountDetail = useCallback(
    async (aid: string) => {
      try {
        const res = await api.getAccountDetail(aid, authToken);
        setDetailAccount(res.account);
        setDetailSignals(res.signals);
        setDetailRuns(res.runs);
        setDetailAudits(res.audit_logs);
      } catch (err) {
        notify("error", err instanceof Error ? err.message : "Failed to load account workspace");
        setSelectedAccountId(null);
      }
    },
    [authToken, notify],
  );

  useEffect(() => {
    loadPortfolio();
    loadSuiteSync();
  }, [loadPortfolio, loadSuiteSync]);

  useEffect(() => {
    if (selectedAccountId) {
      loadAccountDetail(selectedAccountId);
    } else {
      setDetailAccount(null);
    }
  }, [selectedAccountId, loadAccountDetail]);

  const handleSignOut = async () => {
    const sb = getSupabaseClient();
    if (sb) await sb.auth.signOut();
    setAuthToken(null);
    setUserEmail(null);
    setSelectedAccountId(null);
    notify("info", "Signed out — switched back to Public Demo Sandbox.");
  };

  const isSidebarWide = sidebarMode === "expanded" || (sidebarMode === "hover" && sidebarHovered);

  const navItems: Array<{ id: NavSection; label: string; icon: React.ComponentType<{ className?: string }>; badge?: number }> = [
    { id: "accounts", label: "Target Accounts", icon: Building2, badge: accounts.length },
    { id: "webhooks", label: "Watchlist & Webhooks", icon: Radar, badge: webhooks.length },
    { id: "suite", label: "Shared Suite Sync", icon: Layers, badge: suiteSyncData?.rate_card_count },
    { id: "vault", label: "BYOK Vault", icon: KeyRound },
  ];

  return (
    <div className="flex min-h-screen bg-[var(--bg-app)] text-[var(--text-primary)]">
      {/* Persistent Collapsible Supabase Left Sidebar */}
      <aside
        onMouseEnter={() => sidebarMode === "hover" && setSidebarHovered(true)}
        onMouseLeave={() => sidebarMode === "hover" && setSidebarHovered(false)}
        className={`sticky top-0 z-30 flex h-screen shrink-0 flex-col justify-between border-r border-[var(--border-subtle)] bg-[var(--bg-sidebar)] transition-all duration-200 ${
          isSidebarWide ? "w-60" : "w-16"
        }`}
      >
        <div>
          {/* Brand Logo */}
          <div className="flex h-14 items-center gap-3 border-b border-[var(--border-subtle)] px-3.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-500 text-white shadow-sm">
              <Zap className="h-5 w-5" />
            </div>
            {isSidebarWide && (
              <div className="min-w-0">
                <div className="truncate text-sm font-bold tracking-tight">AccountPilot</div>
                <div className="truncate text-[10px] font-medium uppercase tracking-wider text-emerald-500">
                  Autonomous Suite #2
                </div>
              </div>
            )}
          </div>

          {/* Navigation Items */}
          <nav className="space-y-1 p-2.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeNav === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setActiveNav(item.id);
                    if (item.id !== "accounts") setSelectedAccountId(null);
                  }}
                  title={!isSidebarWide ? item.label : undefined}
                  className={`flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-xs font-medium transition ${
                    active
                      ? "bg-emerald-500/12 text-emerald-500"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <span className="flex items-center gap-3 min-w-0">
                    <Icon className="h-4 w-4 shrink-0" />
                    {isSidebarWide && <span className="truncate">{item.label}</span>}
                  </span>
                  {isSidebarWide && item.badge !== undefined && (
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        active ? "bg-emerald-500/20 text-emerald-500" : "bg-[var(--bg-subtle)] text-[var(--text-muted)]"
                      }`}
                    >
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Bottom Sidebar Control (Supabase Style: Expanded / Collapsed / Expand on hover) */}
        <div className="relative border-t border-[var(--border-subtle)] p-2.5">
          <button
            onClick={() => setSidebarMenuOpen((v) => !v)}
            className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
          >
            <PanelLeft className="h-4 w-4 shrink-0" />
            {isSidebarWide && <span>Sidebar control</span>}
          </button>

          <AnimatePresence>
            {sidebarMenuOpen && (
              <motion.div
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 6 }}
                className="absolute bottom-14 left-2.5 z-40 w-48 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1.5 shadow-xl text-xs"
              >
                <div className="px-2.5 py-1.5 text-[10px] font-semibold uppercase text-[var(--text-muted)]">
                  Sidebar control
                </div>
                {(
                  [
                    { id: "expanded", label: "Expanded" },
                    { id: "collapsed", label: "Collapsed" },
                    { id: "hover", label: "Expand on hover" },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.id}
                    onClick={() => {
                      setSidebarMode(opt.id);
                      setSidebarMenuOpen(false);
                    }}
                    className={`flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left hover:bg-[var(--bg-subtle)] ${
                      sidebarMode === opt.id ? "font-semibold text-emerald-500" : "text-[var(--text-secondary)]"
                    }`}
                  >
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        sidebarMode === opt.id ? "bg-emerald-500" : "bg-transparent"
                      }`}
                    />
                    {opt.label}
                  </button>
                ))}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </aside>

      {/* Main Content Area (Only center canvas changes!) */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/85 px-5 backdrop-blur-md">
          <div className="flex items-center gap-2.5 text-xs">
            <span className="font-semibold text-[var(--text-primary)]">
              {userEmail ? userEmail.split("@")[0] : "Public Demo Sandbox"}
            </span>
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-bold tracking-wider ${
                authToken
                  ? "bg-emerald-500/15 text-emerald-500"
                  : "bg-amber-500/15 text-amber-500"
              }`}
            >
              {authToken ? "LIVE RLS" : "FREE DEMO"}
            </span>
            <span className="hidden sm:inline text-[var(--text-muted)]">· LangGraph Multi-Agent Orchestrator</span>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setDarkMode((d) => !d)}
              className="rounded-xl border border-[var(--border-subtle)] p-2 text-[var(--text-secondary)] hover:border-emerald-500 hover:text-emerald-500"
              title="Toggle Light / Dark Mode"
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {authToken ? (
              <button
                onClick={handleSignOut}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-medium hover:border-rose-500 hover:text-rose-500"
              >
                <LogOut className="h-3.5 w-3.5" /> Sign Out
              </button>
            ) : (
              <button
                onClick={() => setAuthModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-600"
              >
                <LogIn className="h-3.5 w-3.5" /> Sign In (Live RLS)
              </button>
            )}
          </div>
        </header>

        {/* Center Canvas */}
        <main className="mx-auto w-full max-w-7xl flex-1 p-5 sm:p-6">
          {activeNav === "accounts" && !selectedAccountId && (
            <AccountsHubView
              accounts={accounts}
              metrics={metrics}
              loading={loadingAccounts}
              isDemo={!authToken}
              onSelectAccount={(id) => setSelectedAccountId(id)}
              onCreateAccount={async (payload: {
                company_name: string;
                industry: string;
                website_url: string;
                objective: string;
                incumbent_competitor: string;
                output_language: OutputLanguage;
                currency: CurrencyCode;
                notes: string;
              }) => {
                const res = await api.createAccount(payload, authToken);
                await loadPortfolio();
                setSelectedAccountId(res.account.account_id);
                notify("success", `Target account "${res.account.company_name}" created!`);
              }}
              onDeleteAccount={async (aid) => {
                await api.deleteAccount(aid, authToken);
                await loadPortfolio();
                notify("info", "Target account removed.");
              }}
              onScanAccount={async (aid) => {
                const res = await api.watchlistScan(aid, authToken);
                await loadPortfolio();
                notify(res.new_signals_found > 0 ? "success" : "info", res.summary);
              }}
            />
          )}

          {activeNav === "accounts" && selectedAccountId && detailAccount && (
            <AccountWorkspaceView
              account={detailAccount}
              signals={detailSignals}
              runs={detailRuns}
              auditLogs={detailAudits}
              webhooks={webhooks}
              token={authToken}
              onBack={() => {
                setSelectedAccountId(null);
                loadPortfolio();
              }}
              onRefresh={async () => {
                await Promise.all([loadAccountDetail(selectedAccountId), loadPortfolio()]);
              }}
              notify={notify}
            />
          )}

          {activeNav === "webhooks" && (
            <WatchlistWebhooksView
              accounts={accounts}
              webhooks={webhooks}
              auditLogs={globalAudits}
              onCreateWebhook={async (payload) => {
                await api.createWebhook(payload, authToken);
                await loadPortfolio();
                notify("success", `Webhook "${payload.name}" registered.`);
              }}
              onDeleteWebhook={async (wid) => {
                await api.deleteWebhook(wid, authToken);
                await loadPortfolio();
                notify("info", "Webhook removed.");
              }}
              onScanAccount={async (aid) => {
                const res = await api.watchlistScan(aid, authToken);
                await loadPortfolio();
                notify(res.new_signals_found > 0 ? "success" : "info", res.summary);
              }}
              onSelectAccount={(aid) => {
                setActiveNav("accounts");
                setSelectedAccountId(aid);
              }}
            />
          )}

          {activeNav === "suite" && (
            <SharedSuiteSyncView
              syncData={suiteSyncData}
              loading={syncLoading}
              onRefresh={loadSuiteSync}
            />
          )}

          {activeNav === "vault" && (
            <ByokVaultView
              vault={vault}
              isAuthenticated={Boolean(authToken)}
              onOpenAuth={() => setAuthModalOpen(true)}
              onSave={async (payload) => {
                const updated = await api.saveVault(payload, authToken);
                setVault(updated);
                notify("success", "BYOK API credentials encrypted & synced to Shared Supabase Vault.");
              }}
              onClear={async () => {
                await api.clearVault(authToken);
                const fresh = await api.getVault(authToken);
                setVault(fresh);
                notify("info", "Encrypted BYOK credentials wiped.");
              }}
            />
          )}
        </main>
      </div>

      {/* Supabase Auth Modal */}
      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onSuccess={(email) => {
          notify("success", `Signed in as ${email} — Live RLS & Shared Suite Sync active!`);
        }}
        notify={notify}
      />

      {/* Global Animated Toast Notifications */}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-sm">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, y: 16, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 10, scale: 0.96 }}
              className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-xs font-medium shadow-xl backdrop-blur-md ${
                t.type === "success"
                  ? "border-emerald-500/40 bg-[var(--bg-surface)] text-emerald-500"
                  : t.type === "error"
                    ? "border-rose-500/40 bg-[var(--bg-surface)] text-rose-500"
                    : "border-blue-500/40 bg-[var(--bg-surface)] text-blue-400"
              }`}
            >
              {t.type === "success" && <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />}
              {t.type === "error" && <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />}
              {t.type === "info" && <Info className="mt-0.5 h-4 w-4 shrink-0" />}
              <span className="text-[var(--text-primary)]">{t.message}</span>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
