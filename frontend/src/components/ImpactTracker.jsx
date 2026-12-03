import React, { useState } from "react";
import { Bar } from "react-chartjs-2";
import { TrendingDown, PlusCircle } from "lucide-react";

const VERDICT_COLORS = {
  HIGH_IMPACT: "bg-emerald-100 text-emerald-800 border-emerald-300",
  MODERATE_IMPACT: "bg-sky-100 text-sky-800 border-sky-300",
  MONITORING: "bg-amber-100 text-amber-800 border-amber-300",
  NEUTRAL: "bg-slate-100 text-slate-800 border-slate-300",
  NEEDS_REVIEW: "bg-red-100 text-red-800 border-red-300",
};

export default function ImpactTracker({ interventions = [], userRole, onCreateIntervention }) {
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    district_name: "Morena",
    block_name: "Ambah",
    department_code: "ENERGY",
    title: "",
    action_taken: "",
    start_date: "2026-11-28",
  });
  const [statusMsg, setStatusMsg] = useState("");

  const canCreate = ["STATE_ANALYST", "DEPT_OFFICER", "DISTRICT_COLLECTOR"].includes(userRole);

  const chartData = {
    labels: interventions.map((i) => `${i.district_name} (${i.department_code})`),
    datasets: [
      {
        label: "Baseline Weekly Volume",
        data: interventions.map((i) => i.baseline_weekly_vol),
        backgroundColor: "#94A3B8",
      },
      {
        label: "Post-Intervention Weekly Volume",
        data: interventions.map((i) => i.post_weekly_vol),
        backgroundColor: "#047857",
      },
    ],
  };

  async function handleAdd(e) {
    e.preventDefault();
    setStatusMsg("");
    try {
      await onCreateIntervention(form);
      setShowForm(false);
      setForm({ ...form, title: "", action_taken: "" });
      setStatusMsg("New preventive intervention logged and added to Before/After impact monitoring.");
    } catch (err) {
      setStatusMsg(`Error: ${err.message}`);
    }
  }

  return (
    <div className="space-y-6">
      <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2">
            <TrendingDown className="w-5 h-5 text-emerald-700" />
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Preventive Intervention Impact Measurement (Before vs. After)
              </h3>
              <p className="text-xs text-slate-500">
                Tracks 45-day pre/post weekly complaint volume and repeat-grievance reduction.
              </p>
            </div>
          </div>
          {canCreate && (
            <button
              onClick={() => setShowForm(!showForm)}
              className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded bg-gov-navy text-white hover:bg-slate-800"
            >
              <PlusCircle className="w-3.5 h-3.5" />
              Log Field Intervention
            </button>
          )}
        </div>

        {statusMsg && <div className="mb-3 text-xs font-medium text-emerald-800 bg-emerald-50 p-2 rounded">{statusMsg}</div>}

        {showForm && (
          <form onSubmit={handleAdd} className="mb-5 p-4 bg-slate-50 border border-slate-200 rounded-lg space-y-3 text-xs">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <input
                placeholder="District (e.g. Morena)"
                value={form.district_name}
                onChange={(e) => setForm({ ...form, district_name: e.target.value })}
                className="border rounded p-2"
                required
              />
              <input
                placeholder="Block (optional)"
                value={form.block_name}
                onChange={(e) => setForm({ ...form, block_name: e.target.value })}
                className="border rounded p-2"
              />
              <select
                value={form.department_code}
                onChange={(e) => setForm({ ...form, department_code: e.target.value })}
                className="border rounded p-2"
              >
                {["ENERGY", "PHE", "REVENUE", "PANCHAYAT", "URBAN", "AGRICULTURE", "HEALTH", "SOCIAL_JUSTICE"].map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
              <input
                type="date"
                value={form.start_date}
                onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                className="border rounded p-2"
                required
              />
            </div>
            <input
              placeholder="Intervention Title"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="w-full border rounded p-2"
              required
            />
            <textarea
              rows={2}
              placeholder="Describe preventive field action taken..."
              value={form.action_taken}
              onChange={(e) => setForm({ ...form, action_taken: e.target.value })}
              className="w-full border rounded p-2"
              required
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowForm(false)} className="px-3 py-1 border rounded">Cancel</button>
              <button type="submit" className="px-4 py-1 bg-emerald-700 text-white rounded font-semibold">Save Intervention</button>
            </div>
          </form>
        )}

        <div className="h-64 mb-6">
          <Bar
            data={chartData}
            options={{
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { position: "bottom" } },
              scales: { y: { beginAtZero: true } },
            }}
          />
        </div>

        <div className="space-y-3">
          {interventions.map((item) => (
            <div key={item.intervention_id} className="border border-slate-200 rounded-lg p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div>
                  <span className="font-mono text-xs font-bold text-slate-700">{item.intervention_id}</span>
                  <span className="ml-2 text-xs font-semibold text-slate-600">
                    {item.district_name}{item.block_name ? ` / ${item.block_name}` : ""} • {item.department_code} • Started {item.start_date}
                  </span>
                  <h4 className="text-sm font-semibold text-slate-900 mt-1">{item.title}</h4>
                </div>
                <span className={`text-[11px] font-bold px-2.5 py-1 rounded border ${VERDICT_COLORS[item.impact_verdict] || "bg-slate-100"}`}>
                  {item.impact_verdict}
                </span>
              </div>
              <p className="text-xs text-slate-600 mb-3">{item.action_taken}</p>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs bg-slate-50 border border-slate-200 rounded p-2.5">
                <div>
                  <div className="text-slate-500">Pre / Post Weekly Vol</div>
                  <div className="font-bold">{item.baseline_weekly_vol} → {item.post_weekly_vol} ({item.volume_change_pct > 0 ? `+${item.volume_change_pct}%` : `${item.volume_change_pct}%`})</div>
                </div>
                <div>
                  <div className="text-slate-500">Pre / Post Repeat %</div>
                  <div className="font-bold">{item.baseline_repeat_pct}% → {item.post_repeat_pct}%</div>
                </div>
                <div>
                  <div className="text-slate-500">Repeat Reduction</div>
                  <div className="font-bold text-emerald-700">{item.repeat_reduction_pct}%</div>
                </div>
                <div>
                  <div className="text-slate-500">Sample Window</div>
                  <div className="font-bold">{item.pre_window_count} pre / {item.post_window_count} post</div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
