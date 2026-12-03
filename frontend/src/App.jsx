import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Eye,
  EyeOff,
  FileCheck2,
  Layers,
  Loader2,
  LogOut,
  MapPin,
  MessageSquare,
  RefreshCw,
  Shield,
  Sparkles,
  TrendingDown,
  WifiOff,
} from "lucide-react";
import { api, clearAuthSession, getApiBase, getSavedUser, setAuthSession } from "./services/api";
import DisclaimerBanner from "./components/DisclaimerBanner";
import OverviewCharts from "./components/OverviewCharts";
import HotspotMap from "./components/HotspotMap";
import ClustersAndDuplicates from "./components/ClustersAndDuplicates";
import AlertsAndRecommendations from "./components/AlertsAndRecommendations";
import ImpactTracker from "./components/ImpactTracker";
import LiveAnalyzer from "./components/LiveAnalyzer";
import AuditLogsPanel from "./components/AuditLogsPanel";
import UserProblemsPanel from "./components/UserProblemsPanel";

const DEMO_ACCOUNTS = [
  { label: "State Analyst", username: "state_analyst", pass: "MP181@StateDemo" },
  { label: "Energy Officer", username: "energy_officer", pass: "MP181@EnergyDemo" },
  { label: "PHE Water", username: "phe_officer", pass: "MP181@PheDemo" },
  { label: "Morena Collector", username: "morena_collector", pass: "MP181@MorenaDemo" },
  { label: "Auditor", username: "audit_officer", pass: "MP181@AuditDemo" },
];

export default function App() {
  const [user, setUser] = useState(getSavedUser());
  const [username, setUsername] = useState("state_analyst");
  const [password, setPassword] = useState("MP181@StateDemo");
  const [showPassword, setShowPassword] = useState(false);
  const [authError, setAuthError] = useState("");
  const [loggingIn, setLoggingIn] = useState(false);
  const [backendStatus, setBackendStatus] = useState("checking");
  const [backendDetail, setBackendDetail] = useState("");
  const [loadError, setLoadError] = useState("");
  const [tab, setTab] = useState("overview");
  const [insightsView, setInsightsView] = useState("alerts");
  const [rerunning, setRerunning] = useState(false);

  const [overview, setOverview] = useState(null);
  const [clusters, setClusters] = useState([]);
  const [duplicates, setDuplicates] = useState([]);
  const [hotspots, setHotspots] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [interventions, setInterventions] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [grievances, setGrievances] = useState([]);
  const [loading, setLoading] = useState(false);

  async function checkBackendHealth() {
    setBackendStatus("checking");
    setBackendDetail("");
    try {
      await api.health();
      setBackendStatus("online");
    } catch (err) {
      setBackendStatus("offline");
      setBackendDetail(err.message || "Backend API is unreachable.");
    }
  }

  async function loadAllData(currentUser) {
    if (!currentUser) return;
    setLoading(true);
    setLoadError("");
    try {
      const [ov, cl, du, hs, al, rc, iv, gr] = await Promise.all([
        api.getOverview(),
        api.getClusters(),
        api.getDuplicates(),
        api.getHotspots(),
        api.getAlerts(),
        api.getRecommendations(),
        api.getInterventions(),
        api.getGrievances({ limit: 500 }),
      ]);
      setOverview(ov);
      setClusters(cl.items || []);
      setDuplicates(du.items || []);
      setHotspots(hs.items || []);
      setAlerts(al.items || []);
      setRecommendations(rc.items || []);
      setInterventions(iv.items || []);
      setGrievances(gr.items || []);

      if (["STATE_ANALYST", "AUDITOR"].includes(currentUser.role)) {
        const logs = await api.getAuditLogs(80);
        setAuditLogs(logs.items || []);
      }
    } catch (err) {
      if (err.status === 401 || !getSavedUser()) {
        clearAuthSession();
        setUser(null);
        setOverview(null);
        setAuthError("Your session expired or is invalid. Please sign in again.");
      } else {
        setLoadError(err.message || "Failed to load dashboard data.");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (user) {
      loadAllData(user);
    } else {
      checkBackendHealth();
    }
  }, [user]);

  async function handleLogin(e) {
    e.preventDefault();
    if (loggingIn) return;
    const trimmedUsername = username.trim();
    if (!trimmedUsername || !password) {
      setAuthError("Please enter both username and password.");
      return;
    }
    setAuthError("");
    setLoggingIn(true);
    try {
      const res = await api.login(trimmedUsername, password);
      setAuthSession(res.access_token, res.user);
      setUser(res.user);
      setTab("overview");
      setBackendStatus("online");
    } catch (err) {
      setAuthError(err.message || "Sign in failed.");
      if (err.status === 0 || err.status >= 500) {
        checkBackendHealth();
      }
    } finally {
      setLoggingIn(false);
    }
  }

  function handleLogout() {
    clearAuthSession();
    setUser(null);
    setOverview(null);
    setAuthError("");
    setLoadError("");
  }

  if (!user) {
    return (
      <div className="min-h-screen relative overflow-hidden bg-gradient-to-br from-[#071426] via-[#0F2942] to-[#0D3A46] flex flex-col">
        {/* Animated Aurora & Grid Background */}
        <div className="pointer-events-none fixed inset-0 login-grid-bg" />
        <div className="pointer-events-none fixed -top-24 -left-24 w-96 h-96 rounded-full bg-amber-500/20 blur-3xl animate-float-orb" />
        <div className="pointer-events-none fixed top-1/3 -right-24 w-[28rem] h-[28rem] rounded-full bg-sky-400/20 blur-3xl animate-float-orb-reverse" />
        <div className="pointer-events-none fixed -bottom-24 left-1/3 w-80 h-80 rounded-full bg-emerald-400/15 blur-3xl animate-float-orb" />

        <DisclaimerBanner dark />

        <div className="relative z-10 flex-1 flex items-center justify-center p-4 sm:p-6">
          <div className="w-full max-w-md bg-white/95 backdrop-blur-xl border border-white/40 rounded-3xl shadow-2xl p-6 sm:p-7 space-y-5 animate-fade-slide">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-gov-navy to-sky-800 text-amber-400 flex items-center justify-center font-extrabold text-base shadow-md">
                  181
                </div>
                <div>
                  <h1 className="text-lg font-extrabold text-slate-900 tracking-tight">SANKALP AI</h1>
                  <p className="text-xs text-slate-500">MP CM Helpline 181 Intelligence</p>
                </div>
              </div>

              <div className="shrink-0">
                {backendStatus === "checking" && (
                  <span className="inline-flex items-center gap-1.5 text-[11px] px-2.5 py-1 rounded-full bg-slate-100 text-slate-600 font-medium">
                    <Loader2 className="w-3 h-3 animate-spin" /> Connecting
                  </span>
                )}
                {backendStatus === "online" && (
                  <span className="inline-flex items-center gap-1.5 text-[11px] px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
                    <span className="relative flex h-2 w-2">
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                      <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
                    </span>
                    API Live
                  </span>
                )}
                {backendStatus === "offline" && (
                  <button
                    type="button"
                    onClick={checkBackendHealth}
                    className="inline-flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100 transition"
                    title="Retry backend connection"
                  >
                    <WifiOff className="w-3 h-3" /> Retry API
                  </button>
                )}
              </div>
            </div>

            {backendStatus === "offline" && (
              <div className="text-[11px] bg-amber-50 border border-amber-200 text-amber-900 rounded-xl p-3 space-y-1">
                <div className="font-semibold">Backend API not reachable yet</div>
                <div className="text-amber-800">{backendDetail}</div>
                <div className="font-mono text-[10px] text-amber-700 break-all">
                  Endpoint: {getApiBase()}/auth/login
                </div>
              </div>
            )}

            <div className="bg-slate-50/90 border border-slate-200/80 rounded-2xl p-3 text-xs space-y-2">
              <div className="font-semibold text-slate-700 flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-amber-600" />
                One-Click Demo Roles
              </div>
              <div className="flex flex-wrap gap-1.5">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.username}
                    type="button"
                    onClick={() => {
                      setUsername(acc.username);
                      setPassword(acc.pass);
                      setAuthError("");
                    }}
                    className={`px-2.5 py-1 rounded-full border text-[11px] font-medium transition-all duration-150 ${
                      username === acc.username
                        ? "bg-gov-navy text-white border-gov-navy shadow-sm scale-[1.02]"
                        : "bg-white text-slate-700 border-slate-200 hover:border-slate-300 hover:bg-slate-100"
                    }`}
                  >
                    {acc.label}
                  </button>
                ))}
              </div>
            </div>

            <form onSubmit={handleLogin} className="space-y-3.5 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1" htmlFor="login-username">
                  Username
                </label>
                <input
                  id="login-username"
                  autoComplete="username"
                  value={username}
                  onChange={(e) => {
                    setUsername(e.target.value);
                    if (authError) setAuthError("");
                  }}
                  className="w-full bg-white border border-slate-300 rounded-xl p-2.5 focus:outline-none focus:ring-2 focus:ring-gov-navy/20 focus:border-gov-navy transition"
                  required
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1" htmlFor="login-password">
                  Password
                </label>
                <div className="relative">
                  <input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (authError) setAuthError("");
                    }}
                    className="w-full bg-white border border-slate-300 rounded-xl p-2.5 pr-10 focus:outline-none focus:ring-2 focus:ring-gov-navy/20 focus:border-gov-navy transition"
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute inset-y-0 right-0 px-3 flex items-center text-slate-400 hover:text-slate-600"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>
              {authError && (
                <div className="text-red-700 bg-red-50 border border-red-200 p-2.5 rounded-xl" role="alert">
                  {authError}
                </div>
              )}
              <button
                type="submit"
                disabled={loggingIn}
                className="w-full py-2.5 rounded-xl bg-gradient-to-r from-gov-navy to-sky-900 text-white font-semibold hover:shadow-lg hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-60 disabled:cursor-not-allowed transition-all duration-200 inline-flex items-center justify-center gap-2"
              >
                {loggingIn ? <Loader2 className="w-4 h-4 animate-spin" /> : <ArrowRight className="w-4 h-4" />}
                {loggingIn ? "Signing In..." : "Enter Command Center"}
              </button>
            </form>
          </div>
        </div>
      </div>
    );
  }

  const navItems = [
    { id: "overview", label: "Overview", icon: Activity },
    { id: "problems", label: "Citizen Problems", icon: MessageSquare },
    { id: "map", label: "Hotspot Map", icon: MapPin },
    { id: "insights", label: "Insights & Actions", icon: Sparkles },
    { id: "analyzer", label: "Live Triage", icon: Cpu },
    ...(["STATE_ANALYST", "AUDITOR"].includes(user.role)
      ? [{ id: "audit", label: "Audit Logs", icon: FileCheck2 }]
      : []),
  ];

  const kpis = overview?.kpis || {};

  return (
    <div className="min-h-screen relative flex flex-col bg-gradient-to-br from-slate-100 via-sky-50/70 to-amber-50/40">
      {/* Ambient Animated Background */}
      <div className="pointer-events-none fixed inset-0 civic-grid-bg z-0" />
      <div className="pointer-events-none fixed -top-28 right-10 w-96 h-96 rounded-full bg-sky-300/20 blur-3xl animate-float-orb z-0" />
      <div className="pointer-events-none fixed bottom-0 -left-24 w-[28rem] h-[28rem] rounded-full bg-amber-300/20 blur-3xl animate-float-orb-reverse z-0" />
      <div className="pointer-events-none fixed top-1/2 left-1/2 w-80 h-80 rounded-full bg-emerald-300/15 blur-3xl animate-float-orb z-0" />

      <DisclaimerBanner />

      <header className="relative z-20 bg-gov-navy/95 backdrop-blur-md text-white px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-4 shadow-md border-b border-white/10">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-amber-400 to-amber-500 text-slate-950 font-extrabold flex items-center justify-center shadow-sm">
            181
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-bold leading-tight tracking-tight">SANKALP AI</h1>
              <span className="hidden sm:inline-flex items-center gap-1.5 text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-400/25 font-medium">
                <span className="relative flex h-1.5 w-1.5">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                  <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-emerald-400" />
                </span>
                Live Analytics
              </span>
            </div>
            <p className="text-[11px] text-slate-300">
              MP CM Helpline 181 • Preventive Grievance Intelligence
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5 text-xs">
          <div className="bg-white/10 border border-white/15 rounded-xl px-3 py-1.5 flex items-center gap-2">
            <Shield className="w-4 h-4 text-amber-400 shrink-0" />
            <div>
              <div className="font-semibold leading-tight">{user.full_name}</div>
              <div className="text-[10px] text-slate-300">
                {user.role}
                {user.department_code ? ` • ${user.department_code}` : ""}
                {user.district_name ? ` • ${user.district_name}` : ""}
              </div>
            </div>
          </div>

          {user.role === "STATE_ANALYST" && (
            <button
              onClick={async () => {
                if (rerunning) return;
                setRerunning(true);
                try {
                  await api.rerunPipeline();
                  await loadAllData(user);
                } finally {
                  setRerunning(false);
                }
              }}
              disabled={rerunning}
              className="inline-flex items-center gap-1.5 bg-white/10 hover:bg-white/20 border border-white/15 px-3 py-2 rounded-xl font-medium transition disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${rerunning ? "animate-spin" : ""}`} />
              <span className="hidden sm:inline">{rerunning ? "Running..." : "Re-run ML"}</span>
            </button>
          )}

          <button
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 bg-red-500/90 hover:bg-red-600 px-3 py-2 rounded-xl font-medium transition shadow-sm"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Sign Out</span>
          </button>
        </div>
      </header>

      {/* Clean Pill Navigation */}
      <nav className="relative z-20 glass-card border-b border-slate-200/80 px-4 sm:px-6 py-2">
        <div className="max-w-7xl mx-auto flex items-center gap-1.5 overflow-x-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-all duration-200 ${
                  active
                    ? "bg-gov-navy text-white shadow-sm"
                    : "text-slate-600 hover:text-slate-900 hover:bg-slate-200/60"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {item.label}
              </button>
            );
          })}
        </div>
      </nav>

      <main className="relative z-10 flex-1 max-w-7xl w-full mx-auto p-4 sm:p-6 space-y-6">
        {loadError && (
          <div className="bg-red-50/95 backdrop-blur-sm border border-red-200 text-red-800 rounded-2xl px-4 py-3 text-xs flex items-center justify-between gap-3 shadow-sm">
            <span>{loadError}</span>
            <button
              type="button"
              onClick={() => loadAllData(user)}
              className="px-3 py-1.5 rounded-lg bg-red-700 text-white font-semibold hover:bg-red-800 shrink-0"
            >
              Retry
            </button>
          </div>
        )}

        {loading && !overview ? (
          <div className="glass-card rounded-2xl border border-slate-200/80 py-20 flex flex-col items-center justify-center gap-3 text-sm text-slate-600 shadow-sm">
            <Loader2 className="w-6 h-6 animate-spin text-gov-navy" />
            <span>Loading preventive analytics...</span>
          </div>
        ) : (
          <div key={tab} className="animate-fade-slide space-y-6">
            {tab === "overview" && overview && (
              <div className="space-y-6">
                {/* 4 Clean Animated KPI Cards */}
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <KpiCard
                    label="Total Grievances"
                    value={kpis.total_grievances}
                    sub={`${kpis.pii_tokens_masked ?? 0} PII tokens masked`}
                    delay={0}
                  />
                  <KpiCard
                    label="Repeat Rate"
                    value={kpis.repeat_rate_pct}
                    suffix="%"
                    decimals={1}
                    accent="text-red-600"
                    sub={`${kpis.semantic_duplicates_linked ?? 0} duplicates linked`}
                    delay={60}
                  />
                  <KpiCard
                    label="Critical Hotspots"
                    value={kpis.critical_hotspots}
                    accent="text-amber-600"
                    sub={`${kpis.active_root_cause_clusters ?? 0} root-cause clusters`}
                    delay={120}
                  />
                  <KpiCard
                    label="Active Surge Alerts"
                    value={kpis.predictive_alerts_active}
                    accent="text-emerald-700"
                    sub={`${kpis.pending_recommendations ?? 0} pending reviews`}
                    delay={180}
                  />
                </div>

                {/* Compact Model Health Strip */}
                <div className="glass-card border border-slate-200/80 rounded-2xl px-4 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2 text-slate-600 shadow-sm">
                  <span className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                    <span>
                      <strong>NLP Accuracy:</strong> {(overview.model_metrics.cv_accuracy * 100).toFixed(1)}%
                    </span>
                    <span className="text-slate-300">•</span>
                    <span>
                      <strong>Engine:</strong> {overview.model_metrics.embedding_backend}
                    </span>
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setTab("map")}
                      className="text-gov-navy font-semibold hover:underline"
                    >
                      Open Map →
                    </button>
                    <span className="text-slate-300">|</span>
                    <button
                      type="button"
                      onClick={() => setTab("insights")}
                      className="text-gov-navy font-semibold hover:underline"
                    >
                      Review Actions →
                    </button>
                  </div>
                </div>

                <OverviewCharts
                  weeklyTrend={overview.weekly_trend}
                  departmentBreakdown={overview.department_breakdown}
                  languageBreakdown={overview.language_breakdown}
                />

                <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm overflow-x-auto">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <h3 className="text-sm font-semibold text-slate-800">
                      Recent Grievances (PII-Scrubbed Sample)
                    </h3>
                    <button
                      type="button"
                      onClick={() => setTab("problems")}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-gov-navy bg-gov-navy/5 hover:bg-gov-navy/10 px-3 py-1.5 rounded-lg transition"
                    >
                      Explore All ({grievances.length}) <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-100/80 text-slate-600 uppercase text-[11px]">
                      <tr>
                        <th className="p-2.5 rounded-l-lg">ID</th>
                        <th className="p-2.5">Location</th>
                        <th className="p-2.5">Dept</th>
                        <th className="p-2.5">Repeat</th>
                        <th className="p-2.5 rounded-r-lg">Summary</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {grievances.slice(0, 6).map((g) => (
                        <tr key={g.grievance_id} className="hover:bg-white/70 transition-colors">
                          <td className="p-2.5 font-mono font-semibold text-gov-navy">{g.grievance_id}</td>
                          <td className="p-2.5">
                            {g.district_name} <span className="text-slate-400">/ {g.block_name}</span>
                          </td>
                          <td className="p-2.5 font-medium">{g.predicted_dept}</td>
                          <td className="p-2.5">
                            {g.is_repeat_grievance ? (
                              <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold">
                                {g.repeat_count}x
                              </span>
                            ) : (
                              <span className="text-slate-400">No</span>
                            )}
                          </td>
                          <td className="p-2.5 text-slate-600 max-w-md truncate">{g.raw_text_redacted}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {tab === "problems" && <UserProblemsPanel grievances={grievances} />}
            {tab === "map" && <HotspotMap hotspots={hotspots} />}

            {tab === "insights" && (
              <div className="space-y-5">
                <div className="glass-card border border-slate-200/80 rounded-2xl p-1.5 inline-flex flex-wrap gap-1 shadow-sm">
                  {[
                    { id: "alerts", label: `Alerts & Actions (${alerts.length})`, icon: AlertTriangle },
                    { id: "clusters", label: `Root Causes (${clusters.length})`, icon: Layers },
                    { id: "impact", label: `Impact Tracker (${interventions.length})`, icon: TrendingDown },
                  ].map((sub) => {
                    const SubIcon = sub.icon;
                    const active = insightsView === sub.id;
                    return (
                      <button
                        key={sub.id}
                        type="button"
                        onClick={() => setInsightsView(sub.id)}
                        className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition-all ${
                          active
                            ? "bg-gov-navy text-white shadow-sm"
                            : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
                        }`}
                      >
                        <SubIcon className="w-3.5 h-3.5" />
                        {sub.label}
                      </button>
                    );
                  })}
                </div>

                <div key={insightsView} className="animate-fade-slide">
                  {insightsView === "alerts" && (
                    <AlertsAndRecommendations
                      alerts={alerts}
                      recommendations={recommendations}
                      userRole={user.role}
                      onSubmitFeedback={async (payload) => {
                        await api.submitFeedback(payload);
                        await loadAllData(user);
                      }}
                    />
                  )}
                  {insightsView === "clusters" && (
                    <ClustersAndDuplicates clusters={clusters} duplicates={duplicates} />
                  )}
                  {insightsView === "impact" && (
                    <ImpactTracker
                      interventions={interventions}
                      userRole={user.role}
                      onCreateIntervention={async (payload) => {
                        await api.createIntervention(payload);
                        await loadAllData(user);
                      }}
                    />
                  )}
                </div>
              </div>
            )}

            {tab === "analyzer" && <LiveAnalyzer onAnalyze={(p) => api.analyzeGrievance(p)} />}
            {tab === "audit" && <AuditLogsPanel logs={auditLogs} />}
          </div>
        )}
      </main>
    </div>
  );
}

function AnimatedNumber({ target, decimals = 0 }) {
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    const num = Number(target);
    if (!Number.isFinite(num)) return;
    let rafId = 0;
    const duration = 550;
    const start = performance.now();

    function step(now) {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(num * eased);
      if (progress < 1) {
        rafId = requestAnimationFrame(step);
      }
    }

    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, [target]);

  if (target === undefined || target === null) return "--";
  return decimals > 0 ? display.toFixed(decimals) : Math.round(display).toLocaleString();
}

function KpiCard({ label, value, suffix = "", decimals = 0, accent = "text-gov-navy", sub, delay = 0 }) {
  return (
    <div
      style={{ animationDelay: `${delay}ms` }}
      className="glass-card rounded-2xl border border-slate-200/80 p-4 sm:p-5 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 animate-fade-slide"
    >
      <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wide">{label}</div>
      <div className={`text-2xl sm:text-3xl font-extrabold mt-1.5 ${accent}`}>
        <AnimatedNumber target={value} decimals={decimals} />
        {value !== undefined && value !== null ? suffix : ""}
      </div>
      {sub && <div className="text-[11px] text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}
