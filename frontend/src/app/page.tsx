"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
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
  Check,
  AlertCircle,
  Info,
  Sparkles,
} from "lucide-react";
import { getSupabaseClient } from "@/lib/supabase";
import { api } from "@/lib/api";
import type {
  AccountRecord,
  AgentRunState,
  AuditLogEntry,
  AutomationStatus,
  PortfolioMetrics,
  SignalItem,
  SuiteSyncData,
  ToastItem,
  VaultSummary,
  WatchRule,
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
  // Light Mode default (clean executive dashboard ala Stripe / Ramp / Supabase)
  const [darkMode, setDarkMode] = useState(false);
  const [sidebarMode, setSidebarMode] = useState<SidebarMode>("expanded");
  const [sidebarHovered, setSidebarHovered] = useState(false);
  const [sidebarMenuOpen, setSidebarMenuOpen] = useState(false);
  const [activeNav, setActiveNav] = useState<NavSection>("accounts");

  const [authToken, setAuthToken] = useState<string | null>(null);
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const lastUserIdRef = useRef<string | null>(null);

  const [accounts, setAccounts] = useState<AccountRecord[]>([]);
  const [metrics, setMetrics] = useState<PortfolioMetrics>({
    total_accounts: 0,
    total_opportunity_idr: 0,
    avg_readiness_score: null,
    total_signals: 0,
    total_deltas: 0,
  });
  const [automation, setAutomation] = useState<AutomationStatus | null>(null);
  const [loadingAccounts, setLoadingAccounts] = useState(true);

  const [selectedAccountId, setSelectedAccountId] = useState<string | null>(null);
  const [detailAccount, setDetailAccount] = useState<AccountRecord | null>(null);
  const [detailSignals, setDetailSignals] = useState<SignalItem[]>([]);
  const [detailRuns, setDetailRuns] = useState<AgentRunState[]>([]);
  const [detailAudits, setDetailAudits] = useState<AuditLogEntry[]>([]);
  const [detailWatchRule, setDetailWatchRule] = useState<WatchRule | null>(null);

  const [webhooks, setWebhooks] = useState<WebhookConfig[]>([]);
  const [globalAudits, setGlobalAudits] = useState<AuditLogEntry[]>([]);
  const [suiteSyncData, setSuiteSyncData] = useState<SuiteSyncData | null>(null);
  const [syncLoading, setSyncLoading] = useState(false);
  const [vault, setVault] = useState<VaultSummary | null>(null);

  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const notify = useCallback((type: ToastItem["type"], message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev.slice(-3), { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4000);
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) root.classList.add("dark");
    else root.classList.remove("dark");
  }, [darkMode]);

  useEffect(() => {
    const sb = getSupabaseClient();
    if (!sb) return;
    sb.auth.getSession().then(({ data }) => {
      if (data.session) {
        lastUserIdRef.current = data.session.user.id;
        setAuthToken(data.session.access_token);
        setUserEmail(data.session.user.email || "authenticated");
      }
    });
    const {
      data: { subscription },
    } = sb.auth.onAuthStateChange((event, session) => {
      const nextUid = session?.user?.id || null;
      const nextToken = session?.access_token || null;
      const nextEmail = session?.user?.email || null;
      const userChanged = nextUid !== lastUserIdRef.current;

      lastUserIdRef.current = nextUid;
      setAuthToken((prev) => (prev === nextToken ? prev : nextToken));
      setUserEmail((prev) => (prev === nextEmail ? prev : nextEmail));

      // Only exit active account workspace on true sign-out or switching to a different user,
      // NEVER on Supabase window-focus / tab-switch SIGNED_IN or TOKEN_REFRESHED events for the same user!
      if (event === "SIGNED_OUT" || userChanged) {
        setSelectedAccountId(null);
      }
    });
    return () => subscription.unsubscribe();
  }, []);

  const loadPortfolio = useCallback(async () => {
    setLoadingAccounts(true);
    try {
      const [accRes, whRes, audRes, vaultRes, autoRes] = await Promise.all([
        api.listAccounts(authToken),
        api.listWebhooks(authToken),
        api.listAuditLogs(undefined, authToken),
        api.getVault(authToken),
        api.automationStatus(authToken),
      ]);
      setAccounts(accRes.accounts);
      setMetrics(accRes.metrics);
      setWebhooks(whRes.webhooks);
      setGlobalAudits(audRes.audit_logs);
      setVault(vaultRes);
      setAutomation(autoRes);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Unable to reach backend");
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
      notify("error", err instanceof Error ? err.message : "Catalog sync failed");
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
        setDetailWatchRule(res.watch_rule || null);
      } catch (err) {
        notify("error", err instanceof Error ? err.message : "Could not load account");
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
    notify("info", "Signed out. Switched to demo mode.");
  };

  const isSidebarWide = sidebarMode === "expanded" || (sidebarMode === "hover" && sidebarHovered);

  const navItems: Array<{
    id: NavSection;
    label: string;
    icon: React.ComponentType<{ className?: string; strokeWidth?: number }>;
    badge?: number;
  }> = [
    { id: "accounts", label: "Accounts", icon: Building2, badge: accounts.length },
    { id: "webhooks", label: "Automation", icon: Radar, badge: automation?.active_schedules ?? 0 },
    { id: "suite", label: "My Company", icon: Layers, badge: suiteSyncData?.rate_card_count },
    { id: "vault", label: "API Keys", icon: KeyRound },
  ];

  const inWorkspace = activeNav === "accounts" && Boolean(selectedAccountId && detailAccount);

  return (
    <div className="flex min-h-screen bg-[var(--bg-app)] text-[var(--text-primary)]">
      {/* Persistent Collapsible Sidebar */}
      <aside
        onMouseEnter={() => sidebarMode === "hover" && setSidebarHovered(true)}
        onMouseLeave={() => sidebarMode === "hover" && setSidebarHovered(false)}
        className={`sticky top-0 z-30 flex h-screen shrink-0 flex-col justify-between border-r border-[var(--border-hairline)] bg-[var(--bg-sidebar)] transition-[width] duration-200 ${
          isSidebarWide ? "w-[224px]" : "w-[60px]"
        }`}
      >
        <div>
          <div className="flex h-14 items-center gap-2.5 border-b border-[var(--border-hairline)] px-3.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#10B981] text-white shadow-xs">
              <Sparkles className="h-4 w-4" strokeWidth={1.75} />
            </div>
            {isSidebarWide && (
              <span className="truncate text-[15px] font-semibold tracking-[-0.02em] text-[var(--text-primary)]">
                AccountPilot
              </span>
            )}
          </div>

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
                  className={`flex h-9 w-full items-center justify-between rounded-lg px-2.5 text-[13px] font-medium transition-colors ${
                    active
                      ? "bg-[var(--accent-soft)] text-[var(--accent-strong)]"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <span className="flex min-w-0 items-center gap-2.5">
                    <Icon
                      className={`h-4 w-4 shrink-0 ${active ? "text-[var(--accent-strong)]" : "text-[var(--text-muted)]"}`}
                      strokeWidth={1.6}
                    />
                    {isSidebarWide && <span className="truncate">{item.label}</span>}
                  </span>
                  {isSidebarWide && item.badge !== undefined && (
                    <span
                      className={`tabular-nums rounded-full px-2 py-0.5 font-mono text-[11px] ${
                        active
                          ? "bg-[var(--bg-surface)] text-[var(--accent-strong)]"
                          : "bg-[var(--bg-subtle)] text-[var(--text-muted)]"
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

        <div className="relative border-t border-[var(--border-hairline)] p-2.5">
          <button
            onClick={() => setSidebarMenuOpen((v) => !v)}
            className="flex h-9 w-full items-center gap-2.5 rounded-lg px-2.5 text-[12.5px] text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
          >
            <PanelLeft className="h-4 w-4 shrink-0" strokeWidth={1.5} />
            {isSidebarWide && <span>Sidebar</span>}
          </button>

          <AnimatePresence>
            {sidebarMenuOpen && (
              <motion.div
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 4 }}
                transition={{ duration: 0.14 }}
                className="absolute bottom-14 left-2.5 z-40 w-44 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-1.5 shadow-xl"
              >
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
                    className={`flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-[12.5px] transition-colors hover:bg-[var(--bg-subtle)] ${
                      sidebarMode === opt.id
                        ? "font-medium text-[var(--accent-strong)]"
                        : "text-[var(--text-secondary)]"
                    }`}
                  >
                    <span>{opt.label}</span>
                    {sidebarMode === opt.id && (
                      <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent)]" />
                    )}
                  </button>
                ))}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Clean 56px Top Header */}
        <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between border-b border-[var(--border-hairline)] bg-[var(--bg-surface)]/90 px-6 backdrop-blur-md">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarMode((m) => (m === "collapsed" ? "expanded" : "collapsed"))}
              title="Toggle sidebar"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
            >
              <PanelLeft className="h-4 w-4" strokeWidth={1.6} />
            </button>
            <div className="flex items-center gap-2 text-[13px]">
              <span className="font-medium text-[var(--text-primary)]">
                {userEmail ? userEmail.split("@")[0] : "Demo Workspace"}
              </span>
              <span
                className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium"
                style={{
                  backgroundColor: authToken ? "var(--status-ok-bg)" : "var(--status-warn-bg)",
                  color: authToken ? "var(--status-ok)" : "var(--status-warn)",
                }}
              >
                <span
                  className="h-1.5 w-1.5 rounded-full"
                  style={{ backgroundColor: authToken ? "var(--status-ok)" : "var(--status-warn)" }}
                />
                {authToken ? "Live" : "Demo"}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setDarkMode((d) => !d)}
              title={darkMode ? "Light mode" : "Dark mode"}
              aria-label="Toggle theme"
              className="flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-secondary)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
            >
              {darkMode ? <Sun className="h-4 w-4" strokeWidth={1.6} /> : <Moon className="h-4 w-4" strokeWidth={1.6} />}
            </button>
            {authToken ? (
              <button
                onClick={handleSignOut}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3.5 text-[13px] font-medium text-[var(--text-secondary)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
              >
                <LogOut className="h-3.5 w-3.5" strokeWidth={1.6} />
                Sign out
              </button>
            ) : (
              <button
                onClick={() => setAuthModalOpen(true)}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#10B981] px-4 text-[13px] font-medium text-white shadow-xs transition-colors hover:bg-[#059669]"
              >
                <LogIn className="h-3.5 w-3.5" strokeWidth={1.75} />
                Sign in
              </button>
            )}
          </div>
        </header>

        <main className={inWorkspace ? "min-w-0 flex-1" : "mx-auto w-full max-w-[1320px] flex-1 px-6 py-7"}>
          {activeNav === "accounts" && !selectedAccountId && (
            <AccountsHubView
              accounts={accounts}
              metrics={metrics}
              automation={automation}
              loading={loadingAccounts}
              isDemo={!authToken}
              hasByokKey={Boolean(vault?.has_gemini_key || vault?.has_vertex_key || vault?.has_openai_key)}
              activeModelLabel={
                vault?.default_provider === "vertex"
                  ? `vertex · ${vault.vertex_model || "gemini-2.5-flash"}`
                  : vault?.default_provider === "openai"
                    ? vault.openai_model || "openai"
                    : vault?.gemini_model || "gemini"
              }
              onOpenVault={() => setActiveNav("vault")}
              onSelectAccount={(id) => setSelectedAccountId(id)}
              onAutopilotLaunch={async (payload, onStreamEvent) => {
                try {
                  const res =
                    payload.files && payload.files.length > 0
                      ? await api.autopilotLaunch(payload, authToken)
                      : await api.autopilotLaunchStream(payload, authToken, (evt) => onStreamEvent?.(evt));
                  await Promise.all([loadPortfolio(), loadSuiteSync()]);
                  setSelectedAccountId(res.account.account_id);
                  notify("success", `${res.account.company_name} analyzed (${res.run.llm_provider_used}).`);
                } catch (err) {
                  notify("error", err instanceof Error ? err.message : "Analysis failed");
                  throw err;
                }
              }}
              onDeleteAccount={async (aid) => {
                await api.deleteAccount(aid, authToken);
                await loadPortfolio();
                notify("info", "Account removed.");
              }}
              onTriggerAutomation={async (aid) => {
                const res = await api.triggerAutomationNow(aid, authToken);
                await loadPortfolio();
                notify("success", res.summary);
              }}
            />
          )}

          {inWorkspace && detailAccount && (
            <AccountWorkspaceView
              account={detailAccount}
              signals={detailSignals}
              runs={detailRuns}
              auditLogs={detailAudits}
              watchRule={detailWatchRule}
              webhooks={webhooks}
              catalogSkus={suiteSyncData?.rate_card || []}
              token={authToken}
              isDemo={!authToken}
              hasByokKey={Boolean(vault?.has_gemini_key || vault?.has_vertex_key || vault?.has_openai_key)}
              activeModelLabel={
                vault?.default_provider === "vertex"
                  ? `vertex · ${vault.vertex_model || "gemini-2.5-flash"}`
                  : vault?.default_provider === "openai"
                    ? vault.openai_model || "openai"
                    : vault?.gemini_model || "gemini"
              }
              onOpenVault={() => setActiveNav("vault")}
              onBack={() => {
                setSelectedAccountId(null);
                loadPortfolio();
              }}
              onRefresh={async () => {
                if (selectedAccountId) {
                  await Promise.all([loadAccountDetail(selectedAccountId), loadPortfolio(), loadSuiteSync()]);
                }
              }}
              notify={notify}
            />
          )}

          {activeNav === "webhooks" && (
            <WatchlistWebhooksView
              accounts={accounts}
              automation={automation}
              webhooks={webhooks}
              auditLogs={globalAudits}
              onCreateWebhook={async (payload) => {
                await api.createWebhook(payload, authToken);
                await loadPortfolio();
                notify("success", `Webhook "${payload.name}" connected.`);
              }}
              onDeleteWebhook={async (wid) => {
                await api.deleteWebhook(wid, authToken);
                await loadPortfolio();
                notify("info", "Webhook removed.");
              }}
              onUpdateSchedule={async (aid, hours) => {
                await api.setWatchSchedule(aid, { interval_hours: hours, auto_webhook_on_delta: true }, authToken);
                await loadPortfolio();
                notify("success", hours > 0 ? `Schedule set to every ${hours}h.` : "Monitoring paused.");
              }}
              onTriggerAutomation={async (aid) => {
                const res = await api.triggerAutomationNow(aid, authToken);
                await loadPortfolio();
                notify("success", res.summary);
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
              token={authToken}
              isDemo={!authToken}
              hasByokKey={Boolean(vault?.has_gemini_key || vault?.has_vertex_key || vault?.has_openai_key)}
              onOpenVault={() => setActiveNav("vault")}
              onRefresh={loadSuiteSync}
              notify={notify}
            />
          )}

          {activeNav === "vault" && (
            <ByokVaultView
              vault={vault}
              isAuthenticated={Boolean(authToken)}
              onOpenAuth={() => setAuthModalOpen(true)}
              onScanModels={async (payload) => {
                const res = await api.scanVaultModels(payload, authToken);
                notify("success", `Found ${res.count} available ${payload.provider} models.`);
                return res;
              }}
              onSave={async (payload) => {
                const updated = await api.saveVault(payload, authToken);
                setVault(updated);
                notify("success", "API key & selected model encrypted and saved.");
              }}
              onClear={async () => {
                await api.clearVault(authToken);
                const fresh = await api.getVault(authToken);
                setVault(fresh);
                notify("info", "API keys cleared.");
              }}
            />
          )}
        </main>
      </div>

      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onSuccess={(email) => notify("success", `Signed in as ${email}.`)}
        notify={notify}
      />

      <div className="fixed bottom-5 right-5 z-50 flex max-w-sm flex-col gap-2">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 8 }}
              transition={{ duration: 0.15 }}
              className="surface-card flex items-start gap-2.5 px-4 py-3 text-[13px] shadow-lg"
            >
              {t.type === "success" && (
                <Check className="mt-0.5 h-4 w-4 shrink-0 text-[var(--status-ok)]" strokeWidth={2} />
              )}
              {t.type === "error" && (
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--status-danger)]" strokeWidth={2} />
              )}
              {t.type === "info" && (
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--chart-blue)]" strokeWidth={1.75} />
              )}
              <span className="text-[var(--text-primary)]">{t.message}</span>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
