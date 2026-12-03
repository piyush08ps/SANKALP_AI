import React, { useMemo, useState } from "react";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  Filter,
  MapPin,
  MessageSquare,
  Repeat,
  RotateCcw,
  Search,
  ShieldCheck,
} from "lucide-react";

const URGENCY_BADGES = {
  CRITICAL: "bg-red-100 text-red-800 border-red-200",
  HIGH: "bg-amber-100 text-amber-800 border-amber-200",
  MEDIUM: "bg-sky-100 text-sky-800 border-sky-200",
  LOW: "bg-emerald-100 text-emerald-800 border-emerald-200",
};

const STATUS_BADGES = {
  OPEN: "bg-blue-50 text-blue-800 border-blue-200",
  IN_PROGRESS: "bg-indigo-50 text-indigo-800 border-indigo-200",
  ESCALATED: "bg-red-50 text-red-800 border-red-200",
  REOPENED: "bg-orange-50 text-orange-800 border-orange-200",
  RESOLVED: "bg-emerald-50 text-emerald-800 border-emerald-200",
};

const LANG_LABELS = {
  hi: "Hindi",
  "hi-en": "Hinglish",
  en: "English",
};

const URGENCY_RANK = { CRITICAL: 4, HIGH: 3, MEDIUM: 2, LOW: 1 };
const PAGE_SIZE = 20;

export default function UserProblemsPanel({ grievances = [] }) {
  const [search, setSearch] = useState("");
  const [department, setDepartment] = useState("ALL");
  const [district, setDistrict] = useState("ALL");
  const [urgency, setUrgency] = useState("ALL");
  const [status, setStatus] = useState("ALL");
  const [language, setLanguage] = useState("ALL");
  const [repeatOnly, setRepeatOnly] = useState(false);
  const [sortBy, setSortBy] = useState("newest");
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const [expandedId, setExpandedId] = useState(null);
  const [showFilters, setShowFilters] = useState(false);

  const departments = useMemo(
    () => Array.from(new Set(grievances.map((g) => g.department_code).filter(Boolean))).sort(),
    [grievances]
  );

  const districts = useMemo(
    () => Array.from(new Set(grievances.map((g) => g.district_name).filter(Boolean))).sort(),
    [grievances]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = grievances.filter((g) => {
      if (department !== "ALL" && g.department_code !== department) return false;
      if (district !== "ALL" && g.district_name !== district) return false;
      if (urgency !== "ALL" && g.urgency_level !== urgency) return false;
      if (status !== "ALL" && g.status !== status) return false;
      if (language !== "ALL" && g.language_detected !== language) return false;
      if (repeatOnly && !g.is_repeat_grievance) return false;
      if (q) {
        const haystack = [
          g.grievance_id,
          g.raw_text_redacted,
          g.district_name,
          g.block_name,
          g.ward_or_village,
          g.department_code,
          g.category,
          g.sub_category,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });

    const sorted = [...list];
    if (sortBy === "repeats") {
      sorted.sort((a, b) => (b.repeat_count || 0) - (a.repeat_count || 0));
    } else if (sortBy === "urgency") {
      sorted.sort(
        (a, b) => (URGENCY_RANK[b.urgency_level] || 0) - (URGENCY_RANK[a.urgency_level] || 0)
      );
    } else {
      sorted.sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")));
    }
    return sorted;
  }, [grievances, search, department, district, urgency, status, language, repeatOnly, sortBy]);

  const stats = useMemo(() => {
    let repeats = 0;
    let unresolved = 0;
    let highUrgency = 0;
    filtered.forEach((g) => {
      if (g.is_repeat_grievance) repeats += 1;
      if (g.status !== "RESOLVED") unresolved += 1;
      if (g.urgency_level === "CRITICAL" || g.urgency_level === "HIGH") highUrgency += 1;
    });
    return { total: filtered.length, repeats, unresolved, highUrgency };
  }, [filtered]);

  const hasActiveFilters =
    search !== "" ||
    department !== "ALL" ||
    district !== "ALL" ||
    urgency !== "ALL" ||
    status !== "ALL" ||
    language !== "ALL" ||
    repeatOnly;

  function resetFilters() {
    setSearch("");
    setDepartment("ALL");
    setDistrict("ALL");
    setUrgency("ALL");
    setStatus("ALL");
    setLanguage("ALL");
    setRepeatOnly(false);
    setVisibleCount(PAGE_SIZE);
  }

  const visibleItems = filtered.slice(0, visibleCount);

  const activeFilterCount =
    (department !== "ALL" ? 1 : 0) +
    (district !== "ALL" ? 1 : 0) +
    (urgency !== "ALL" ? 1 : 0) +
    (status !== "ALL" ? 1 : 0) +
    (language !== "ALL" ? 1 : 0) +
    (sortBy !== "newest" ? 1 : 0);

  return (
    <div className="space-y-4">
      <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gov-navy/10 text-gov-navy flex items-center justify-center">
              <MessageSquare className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Citizen Problems Explorer
              </h3>
              <p className="text-xs text-slate-500">
                Browse PII-scrubbed bilingual complaints, repeat patterns, and AI triage notes.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-semibold">
              {stats.total} matching
            </span>
            <span className="px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200 font-semibold">
              {stats.repeats} repeats
            </span>
            <span className="px-2.5 py-1 rounded-full bg-red-50 text-red-700 border border-red-200 font-semibold">
              {stats.highUrgency} high/critical
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setVisibleCount(PAGE_SIZE);
              }}
              placeholder="Search problem text, ID, district, village, or category..."
              className="w-full bg-white/90 border border-slate-300 rounded-xl pl-9 pr-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-gov-navy/20 focus:border-gov-navy transition"
            />
          </div>

          <button
            type="button"
            onClick={() => {
              setRepeatOnly((v) => !v);
              setVisibleCount(PAGE_SIZE);
            }}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border font-semibold transition ${
              repeatOnly
                ? "bg-amber-500 text-white border-amber-500 shadow-sm"
                : "bg-white/90 text-slate-700 border-slate-300 hover:bg-slate-50"
            }`}
          >
            <Repeat className="w-3.5 h-3.5" />
            Repeats Only
          </button>

          <button
            type="button"
            onClick={() => setShowFilters((v) => !v)}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border font-semibold transition ${
              showFilters || activeFilterCount > 0
                ? "bg-gov-navy text-white border-gov-navy shadow-sm"
                : "bg-white/90 text-slate-700 border-slate-300 hover:bg-slate-50"
            }`}
          >
            <Filter className="w-3.5 h-3.5" />
            Filters{activeFilterCount > 0 ? ` (${activeFilterCount})` : ""}
          </button>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="inline-flex items-center gap-1 px-3 py-2 rounded-xl border border-slate-300 bg-white/90 hover:bg-slate-100 text-slate-700 font-medium transition"
              title="Reset all filters"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Reset
            </button>
          )}
        </div>

        {showFilters && (
          <div className="bg-slate-50/90 border border-slate-200/80 rounded-xl p-3 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-xs animate-fade-slide">
            <select
              value={department}
              onChange={(e) => {
                setDepartment(e.target.value);
                setVisibleCount(PAGE_SIZE);
              }}
              className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5"
              aria-label="Filter by department"
            >
              <option value="ALL">All Departments</option>
              {departments.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>

            <select
              value={district}
              onChange={(e) => {
                setDistrict(e.target.value);
                setVisibleCount(PAGE_SIZE);
              }}
              className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5"
              aria-label="Filter by district"
            >
              <option value="ALL">All Districts</option>
              {districts.map((dist) => (
                <option key={dist} value={dist}>
                  {dist}
                </option>
              ))}
            </select>

            <select
              value={urgency}
              onChange={(e) => {
                setUrgency(e.target.value);
                setVisibleCount(PAGE_SIZE);
              }}
              className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5"
              aria-label="Filter by urgency"
            >
              <option value="ALL">All Urgencies</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </select>

            <select
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setVisibleCount(PAGE_SIZE);
              }}
              className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5"
              aria-label="Filter by status"
            >
              <option value="ALL">All Statuses</option>
              <option value="OPEN">OPEN</option>
              <option value="IN_PROGRESS">IN_PROGRESS</option>
              <option value="ESCALATED">ESCALATED</option>
              <option value="REOPENED">REOPENED</option>
              <option value="RESOLVED">RESOLVED</option>
            </select>

            <select
              value={language}
              onChange={(e) => {
                setLanguage(e.target.value);
                setVisibleCount(PAGE_SIZE);
              }}
              className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5"
              aria-label="Filter by language"
            >
              <option value="ALL">All Languages</option>
              <option value="hi">Hindi (hi)</option>
              <option value="hi-en">Hinglish (hi-en)</option>
              <option value="en">English (en)</option>
            </select>

            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5"
              aria-label="Sort citizen problems"
            >
              <option value="newest">Sort: Newest</option>
              <option value="urgency">Sort: Urgency</option>
              <option value="repeats">Sort: Repeats</option>
            </select>
          </div>
        )}
      </div>

      {visibleItems.length === 0 ? (
        <div className="glass-card rounded-2xl border border-slate-200/80 p-10 text-center text-xs text-slate-500 space-y-2">
          <AlertCircle className="w-6 h-6 text-slate-400 mx-auto" />
          <div className="font-semibold text-slate-700">No citizen problems match your current filters.</div>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="px-3.5 py-1.5 rounded-xl bg-gov-navy text-white font-semibold hover:bg-slate-800"
            >
              Clear Filters
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {visibleItems.map((g, idx) => {
            const isExpanded = expandedId === g.grievance_id;
            const urgencyStyle = URGENCY_BADGES[g.urgency_level] || "bg-slate-100 text-slate-700 border-slate-200";
            const statusStyle = STATUS_BADGES[g.status] || "bg-slate-100 text-slate-700 border-slate-200";
            const langLabel = LANG_LABELS[g.language_detected] || String(g.language_detected || "").toUpperCase();

            return (
              <div
                key={g.grievance_id}
                style={{ animationDelay: `${Math.min(idx, 8) * 35}ms` }}
                className="glass-card rounded-2xl border border-slate-200/80 p-4 shadow-sm hover:shadow-md hover:-translate-y-0.5 hover:border-slate-300 transition-all duration-200 space-y-2.5 animate-fade-slide"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-bold text-gov-navy">{g.grievance_id}</span>
                    <span className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${statusStyle}`}>
                      {g.status}
                    </span>
                    <span className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${urgencyStyle}`}>
                      {g.urgency_level}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold">
                      {g.department_code}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-purple-50 text-purple-800 border border-purple-200 text-[11px]">
                      {langLabel} • {g.channel}
                    </span>
                    {g.is_repeat_grievance && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 border border-amber-300 text-[11px] font-semibold">
                        <Repeat className="w-3 h-3" /> Repeat ({g.repeat_count}x)
                      </span>
                    )}
                  </div>

                  <div className="text-[11px] text-slate-500">
                    {String(g.created_at || "").replace("T", " ").slice(0, 16)}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1 font-medium text-slate-800">
                    <MapPin className="w-3.5 h-3.5 text-slate-500" />
                    {g.district_name} / {g.block_name}
                    {g.ward_or_village ? ` • ${g.ward_or_village}` : ""}
                  </span>
                  <span>
                    <strong>Issue Type:</strong> {g.category}
                    {g.sub_category ? ` — ${g.sub_category}` : ""}
                  </span>
                </div>

                <p className="text-sm text-slate-900 bg-slate-50 border border-slate-200/80 rounded-lg p-3 leading-relaxed">
                  {g.raw_text_redacted}
                </p>

                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 pt-0.5">
                  <div className="flex flex-wrap items-center gap-3">
                    {g.pii_redaction_count > 0 && (
                      <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                        <ShieldCheck className="w-3.5 h-3.5" /> {g.pii_redaction_count} PII token(s) masked
                      </span>
                    )}
                    {g.reopen_count > 0 && <span>Reopened: {g.reopen_count}x</span>}
                    {g.duplicate_group_id && (
                      <span className="font-mono text-blue-700">
                        Dup Group: {g.duplicate_group_id}
                        {g.duplicate_score ? ` (${(Number(g.duplicate_score) * 100).toFixed(0)}%)` : ""}
                      </span>
                    )}
                    {g.cluster_id !== "" && g.cluster_id !== undefined && g.cluster_id !== null && (
                      <span>Root-Cause Cluster #{g.cluster_id}</span>
                    )}
                  </div>

                  <button
                    type="button"
                    onClick={() => setExpandedId(isExpanded ? null : g.grievance_id)}
                    className="inline-flex items-center gap-1 text-gov-navy font-semibold hover:underline"
                  >
                    {isExpanded ? (
                      <>
                        Hide AI Triage Details <ChevronUp className="w-3.5 h-3.5" />
                      </>
                    ) : (
                      <>
                        View AI Triage Details <ChevronDown className="w-3.5 h-3.5" />
                      </>
                    )}
                  </button>
                </div>

                {isExpanded && (
                  <div className="mt-2 pt-2.5 border-t border-slate-200 text-xs text-slate-700 grid grid-cols-1 md:grid-cols-2 gap-2 bg-slate-50/70 rounded-lg p-3">
                    <div>
                      <strong>Predicted Dept:</strong> {g.predicted_dept} (
                      {((Number(g.dept_confidence) || 0) * 100).toFixed(1)}% confidence)
                    </div>
                    <div className="font-mono text-[11px] truncate">
                      <strong>De-identified Token:</strong> {g.citizen_token_hash || "N/A"}
                    </div>
                    <div className="md:col-span-2 text-slate-600">
                      <strong>Classification Explanation:</strong> {g.classification_explanation || "N/A"}
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {visibleCount < filtered.length && (
            <div className="text-center pt-2">
              <button
                type="button"
                onClick={() => setVisibleCount((c) => c + PAGE_SIZE)}
                className="px-4 py-2 rounded-lg bg-white border border-slate-300 text-xs font-semibold text-slate-800 hover:bg-slate-50 shadow-sm"
              >
                Show More ({filtered.length - visibleCount} remaining)
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
