import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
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
  { label: "State Nodal Analyst (Full MP)", username: "state_analyst", pass: "MP181@StateDemo" },
  { label: "Energy Dept Officer (Scoped)", username: "energy_officer", pass: "MP181@EnergyDemo" },
  { label: "PHE Water Officer (Scoped)", username: "phe_officer", pass: "MP181@PheDemo" },
  { label: "District Collector (Morena)", username: "morena_collector", pass: "MP181@MorenaDemo" },
  { label: "Governance Auditor (Read-Only)", username: "audit_officer", pass: "MP181@AuditDemo" },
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
      <div className="min-h-screen bg-slate-100 flex flex-col">
        <DisclaimerBanner />
        <div className="flex-1 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 rounded-2xl shadow-lg max-w-md w-full p-6 space-y-5">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-11 h-11 rounded-xl bg-gov-navy text-white flex items-center justify-center font-bold text-lg">
                  181
                </div>
                <div>
                  <h1 className="text-lg font-bold text-slate-900">SANKALP AI</h1>
                  <p className="text-xs text-slate-500">MP CM Helpline 181 • Preventive Grievance Intelligence</p>
                </div>
              </div>

              <div className="shrink-0">
                {backendStatus === "checking" && (
                  <span className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-full bg-slate-100 text-slate-600">
                    <Loader2 className="w-3 h-3 animate-spin" /> Checking API
                  </span>
                )}
                {backendStatus === "online" && (
                  <span className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                    <CheckCircle2 className="w-3 h-3" /> API Connected
                  </span>
                )}
                {backendStatus === "offline" && (
                  <button
                    type="button"
                    onClick={checkBackendHealth}
                    className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100"
                    title="Retry backend connection"
                  >
                    <WifiOff className="w-3 h-3" /> Retry API
                  </button>
                )}
              </div>
            </div>

            {backendStatus === "offline" && (
              <div className="text-[11px] bg-amber-50 border border-amber-200 text-amber-900 rounded-lg p-2.5 space-y-1">
                <div className="font-semibold">Backend API not reachable yet</div>
                <div className="text-amber-800">{backendDetail}</div>
                <div className="font-mono text-[10px] text-amber-700 break-all">
                  Endpoint: {getApiBase()}/auth/login
                </div>
              </div>
            )}

            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs space-y-2">
              <div className="font-semibold text-slate-700">Quick RBAC Role Switch (Demo Credentials):</div>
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
                    className={`px-2 py-1 rounded border text-[11px] ${
                      username === acc.username
                        ? "bg-gov-navy text-white border-gov-navy"
                        : "bg-white text-slate-700 border-slate-300 hover:bg-slate-100"
                    }`}
                  >
                    {acc.label}
                  </button>
                ))}
              </div>
            </div>

            <form onSubmit={handleLogin} className="space-y-3 text-xs">
              <div>
                <label className="block font-semibold mb-1" htmlFor="login-username">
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
                  className="w-full border border-slate-300 rounded-lg p-2.5"
                  required
                />
              </div>
              <div>
                <label className="block font-semibold mb-1" htmlFor="login-password">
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
                    className="w-full border border-slate-300 rounded-lg p-2.5 pr-10"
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
                <div className="text-red-700 bg-red-50 border border-red-200 p-2.5 rounded-lg" role="alert">
                  {authError}
                </div>
              )}
              <button
                type="submit"
                disabled={loggingIn}
                className="w-full py-2.5 rounded-lg bg-gov-navy text-white font-semibold hover:bg-slate-800 disabled:opacity-60 disabled:cursor-not-allowed inline-flex items-center justify-center gap-2"
              >
                {loggingIn && <Loader2 className="w-4 h-4 animate-spin" />}
                {loggingIn ? "Signing In..." : "Sign In with RBAC Session"}
              </button>
            </form>
          </div>
        </div>
      </div>
    );
  }

  const navItems = [
    { id: "overview", label: "Executive Overview", icon: Activity },
    { id: "problems", label: "Citizen Problems", icon: MessageSquare },
    { id: "map", label: "Geospatial Hotspots", icon: MapPin },
    { id: "clusters", label: "Root Causes & Duplicates", icon: Layers },
    { id: "alerts", label: "Alerts & Recommendations", icon: AlertTriangle },
    { id: "impact", label: "Intervention Impact", icon: TrendingDown },
    { id: "analyzer", label: "Live Bilingual NLP Triage", icon: Cpu },
    ...(["STATE_ANALYST", "AUDITOR"].includes(user.role)
      ? [{ id: "audit", label: "Governance Audit Logs", icon: FileCheck2 }]
      : []),
  ];

  const kpis = overview?.kpis || {};

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <DisclaimerBanner />

      <header className="bg-gov-navy text-white px-6 py-3 flex flex-wrap items-center justify-between gap-4 shadow">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-amber-500 text-slate-950 font-extrabold flex items-center justify-center">
            181
          </div>
          <div>
            <h1 className="text-base font-bold leading-tight">
              SANKALP AI — Madhya Pradesh CM Helpline 181 Command Center
            </h1>
            <p className="text-[11px] text-slate-300">
              Root-Cause Intelligence • Bilingual Hindi/English NLP • Geospatial Hotspots • Human-in-the-Loop
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 text-xs">
          <div className="bg-slate-800/80 border border-slate-700 rounded-lg px-3 py-1.5 flex items-center gap-2">
            <Shield className="w-4 h-4 text-amber-400" />
            <div>
              <div className="font-semibold">{user.full_name}</div>
              <div className="text-[10px] text-slate-300">
                Role: {user.role}
                {user.department_code ? ` • Dept: ${user.department_code}` : ""}
                {user.district_name ? ` • Dist: ${user.district_name}` : ""}
              </div>
            </div>
          </div>

          {user.role === "STATE_ANALYST" && (
            <button
              onClick={async () => {
                await api.rerunPipeline();
                await loadAllData(user);
              }}
              className="inline-flex items-center gap-1 bg-slate-700 hover:bg-slate-600 px-3 py-2 rounded-lg font-medium"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Re-run ML
            </button>
          )}

          <button
            onClick={handleLogout}
            className="inline-flex items-center gap-1 bg-red-600/90 hover:bg-red-700 px-3 py-2 rounded-lg font-medium"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </header>

      <div className="bg-white border-b border-slate-200 px-6 flex gap-1 overflow-x-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`inline-flex items-center gap-2 px-4 py-3 text-xs font-semibold border-b-2 whitespace-nowrap ${
                active
                  ? "border-gov-navy text-gov-navy"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              <Icon className="w-4 h-4" />
              {item.label}
            </button>
          );
        })}
      </div>

      <main className="flex-1 max-w-7xl w-full mx-auto p-6 space-y-6">
        {loadError && (
          <div className="bg-red-50 border border-red-200 text-red-800 rounded-xl px-4 py-3 text-xs flex items-center justify-between gap-3">
            <span>{loadError}</span>
            <button
              type="button"
              onClick={() => loadAllData(user)}
              className="px-3 py-1 rounded bg-red-700 text-white font-semibold hover:bg-red-800 shrink-0"
            >
              Retry
            </button>
          </div>
        )}
        {loading && !overview ? (
          <div className="text-center py-20 text-sm text-slate-500">Loading preventive analytics...</div>
        ) : (
          <>
            {tab === "overview" && overview && (
              <div className="space-y-6">
                <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
                  <KpiCard label="Total Grievances (Syn)" value={kpis.total_grievances} />
                  <KpiCard label="Repeat Grievance Rate" value={`${kpis.repeat_rate_pct}%`} accent="text-red-700" />
                  <KpiCard label="Duplicates Linked" value={kpis.semantic_duplicates_linked} accent="text-amber-700" />
                  <KpiCard label="Root-Cause Clusters" value={kpis.active_root_cause_clusters} />
                  <KpiCard label="Critical Hotspots" value={kpis.critical_hotspots} accent="text-red-700" />
                  <KpiCard label="PII Tokens Masked" value={kpis.pii_tokens_masked} accent="text-emerald-700" />
                </div>

                <div className="bg-white border border-slate-200 rounded-xl px-4 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2 text-slate-600">
                  <span>
                    <strong>Classifier 5-Fold CV Accuracy:</strong> {(overview.model_metrics.cv_accuracy * 100).toFixed(1)}% •{" "}
                    <strong>Embedding Engine:</strong> {overview.model_metrics.embedding_backend}
                  </span>
                  <span>
                    <strong>Pending Preventive Reviews:</strong> {kpis.pending_recommendations} •{" "}
                    <strong>Active Surge Alerts:</strong> {kpis.predictive_alerts_active}
                  </span>
                </div>

                <OverviewCharts
                  weeklyTrend={overview.weekly_trend}
                  departmentBreakdown={overview.department_breakdown}
                  languageBreakdown={overview.language_breakdown}
                />

                <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <h3 className="text-sm font-semibold text-slate-800">
                      Recent De-Identified & PII-Scrubbed Grievances (Sample)
                    </h3>
                    <button
                      type="button"
                      onClick={() => setTab("problems")}
                      className="text-xs font-semibold text-gov-navy hover:underline"
                    >
                      View All Citizen Problems ({grievances.length}) →
                    </button>
                  </div>
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-100 text-slate-700 uppercase">
                      <tr>
                        <th className="p-2">ID</th>
                        <th className="p-2">District / Block</th>
                        <th className="p-2">Lang</th>
                        <th className="p-2">Dept (Conf)</th>
                        <th className="p-2">Repeat</th>
                        <th className="p-2">Redacted Text</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {grievances.slice(0, 12).map((g) => (
                        <tr key={g.grievance_id} className="hover:bg-slate-50">
                          <td className="p-2 font-mono">{g.grievance_id}</td>
                          <td className="p-2">{g.district_name} / {g.block_name}</td>
                          <td className="p-2 uppercase font-semibold">{g.language_detected}</td>
                          <td className="p-2">{g.predicted_dept} ({(g.dept_confidence * 100).toFixed(0)}%)</td>
                          <td className="p-2">{g.is_repeat_grievance ? `Yes (${g.repeat_count}x)` : "No"}</td>
                          <td className="p-2 text-slate-600 max-w-md truncate">{g.raw_text_redacted}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {tab === "problems" && <UserProblemsPanel grievances={grievances} />}
            {tab === "map" && <HotspotMap hotspots={hotspots} />}
            {tab === "clusters" && <ClustersAndDuplicates clusters={clusters} duplicates={duplicates} />}
            {tab === "alerts" && (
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
            {tab === "impact" && (
              <ImpactTracker
                interventions={interventions}
                userRole={user.role}
                onCreateIntervention={async (payload) => {
                  await api.createIntervention(payload);
                  await loadAllData(user);
                }}
              />
            )}
            {tab === "analyzer" && <LiveAnalyzer onAnalyze={(p) => api.analyzeGrievance(p)} />}
            {tab === "audit" && <AuditLogsPanel logs={auditLogs} />}
          </>
        )}
      </main>
    </div>
  );
}

function KpiCard({ label, value, accent = "text-gov-navy" }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
      <div className="text-[11px] font-medium text-slate-500 uppercase">{label}</div>
      <div className={`text-2xl font-bold mt-1 ${accent}`}>{value ?? "--"}</div>
    </div>
  );
}
