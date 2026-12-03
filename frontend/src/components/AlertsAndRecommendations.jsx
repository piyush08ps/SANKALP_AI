import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, MessageSquarePlus, ShieldCheck } from "lucide-react";

const ALERT_BADGES = {
  URGENT: "bg-red-100 text-red-800 border-red-300",
  WARNING: "bg-amber-100 text-amber-900 border-amber-300",
  WATCH: "bg-sky-100 text-sky-900 border-sky-300",
};

export default function AlertsAndRecommendations({
  alerts = [],
  recommendations = [],
  userRole,
  onSubmitFeedback,
}) {
  const [activeRec, setActiveRec] = useState(null);
  const [decision, setDecision] = useState("ACCEPT");
  const [rating, setRating] = useState(5);
  const [accurate, setAccurate] = useState(true);
  const [notes, setNotes] = useState("");
  const [modifiedAction, setModifiedAction] = useState("");
  const [createIntervention, setCreateIntervention] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [msg, setMsg] = useState("");

  const canReview = ["STATE_ANALYST", "DEPT_OFFICER", "DISTRICT_COLLECTOR"].includes(userRole);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!activeRec) return;
    setSubmitting(true);
    setMsg("");
    try {
      await onSubmitFeedback({
        recommendation_id: activeRec.recommendation_id,
        decision,
        usefulness_rating: Number(rating),
        root_cause_accurate: accurate,
        officer_notes: notes,
        modified_action: decision === "MODIFY" ? modifiedAction : null,
        create_intervention: createIntervention && (decision === "ACCEPT" || decision === "MODIFY"),
      });
      setMsg(`Feedback recorded for ${activeRec.recommendation_id}.`);
      setActiveRec(null);
      setNotes("");
      setModifiedAction("");
    } catch (err) {
      setMsg(`Error: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Predictive Trend Alerts */}
      <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <AlertTriangle className="w-5 h-5 text-red-600" />
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Predictive Surge Alerts (EWMA + 4-Week Slope + Z-Score Anomaly)
            </h3>
            <p className="text-xs text-slate-500">
              Early-warning statistical surges detected before repeat escalation spirals.
            </p>
          </div>
        </div>

        {alerts.length === 0 ? (
          <p className="text-xs text-slate-500">No active surge alerts within your current RBAC scope.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {alerts.map((a) => (
              <div key={a.alert_id} className="border border-slate-200 rounded-lg p-4 bg-slate-50/50">
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className="text-xs font-bold text-slate-900">
                    {a.district_name} • {a.department_code}
                  </span>
                  <span className={`text-[11px] font-bold px-2 py-0.5 rounded border ${ALERT_BADGES[a.alert_severity]}`}>
                    {a.alert_severity} (Z={a.z_score})
                  </span>
                </div>
                <div className="text-xs font-medium text-slate-700 mb-2">{a.category}</div>
                <p className="text-xs text-slate-600 mb-3">{a.rationale}</p>
                <div className="grid grid-cols-4 gap-2 text-center text-[11px] bg-white border border-slate-200 rounded p-2">
                  <div>
                    <div className="text-slate-500">Baseline/wk</div>
                    <div className="font-bold">{a.baseline_weekly_avg}</div>
                  </div>
                  <div>
                    <div className="text-slate-500">Current wk</div>
                    <div className="font-bold text-red-700">{a.current_weekly_cnt}</div>
                  </div>
                  <div>
                    <div className="text-slate-500">Growth</div>
                    <div className="font-bold text-amber-700">+{a.growth_pct}%</div>
                  </div>
                  <div>
                    <div className="text-slate-500">Forecast</div>
                    <div className="font-bold text-blue-800">{a.predicted_next_week}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Explainable Preventive Recommendations */}
      <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-emerald-700" />
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Explainable Preventive Recommendations & Officer Human-in-the-Loop
              </h3>
              <p className="text-xs text-slate-500">
                Advisory field interventions backed by cluster, spatial, and surge evidence. Human officer approval required.
              </p>
            </div>
          </div>
          {msg && <span className="text-xs font-medium text-emerald-700 bg-emerald-50 px-3 py-1 rounded">{msg}</span>}
        </div>

        <div className="space-y-4">
          {recommendations.map((r) => (
            <div key={r.recommendation_id} className="border border-slate-200 rounded-lg p-4">
              <div className="flex flex-wrap items-start justify-between gap-2 mb-2">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-gov-navy">{r.recommendation_id}</span>
                    <span className="text-[11px] px-2 py-0.5 rounded bg-slate-100 font-semibold">
                      {r.district_name}{r.block_name ? ` / ${r.block_name}` : ""} • {r.department_code}
                    </span>
                    <span className="text-[11px] px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 font-medium">
                      Advisory Only • Human Approval Required
                    </span>
                  </div>
                  <h4 className="text-sm font-semibold text-slate-900 mt-1.5">{r.title}</h4>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs bg-blue-50 text-blue-900 px-2 py-1 rounded font-semibold">
                    Est. Repeat Drop: -{r.expected_reduction_pct}%
                  </span>
                  <span className="text-xs bg-slate-100 text-slate-800 px-2 py-1 rounded font-semibold">
                    Status: {r.status}
                  </span>
                </div>
              </div>

              <p className="text-xs text-slate-800 bg-slate-50 border border-slate-200 rounded p-3 mb-2">
                <strong>Recommended Preventive Action:</strong> {r.recommended_action}
              </p>

              <p className="text-xs text-slate-600 mb-3">
                <strong>AI Evidence & Explainability:</strong> {r.evidence_summary?.explainability_note}{" "}
                (Confidence: {(r.confidence_score * 100).toFixed(0)}%)
              </p>

              {r.feedback_history && r.feedback_history.length > 0 && (
                <div className="mb-3 space-y-1">
                  {r.feedback_history.map((fb) => (
                    <div key={fb.feedback_id} className="text-[11px] bg-emerald-50/70 border border-emerald-200 rounded px-2.5 py-1.5 flex items-center justify-between">
                      <span>
                        <CheckCircle2 className="w-3.5 h-3.5 inline mr-1 text-emerald-700" />
                        <strong>{fb.officer_username}</strong> ({fb.decision}, Rating {fb.usefulness_rating}/5): {fb.officer_notes}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {canReview && (
                <button
                  onClick={() => {
                    setActiveRec(r);
                    setModifiedAction(r.recommended_action);
                  }}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded bg-gov-navy text-white hover:bg-slate-800"
                >
                  <MessageSquarePlus className="w-3.5 h-3.5" />
                  Review & Submit Officer Feedback
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Feedback Modal */}
      {activeRec && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <form onSubmit={handleSubmit} className="bg-white rounded-xl max-w-lg w-full p-5 shadow-xl space-y-4">
            <div className="flex justify-between items-start">
              <div>
                <h4 className="text-base font-bold text-slate-900">Officer Oversight Review</h4>
                <p className="text-xs text-slate-500">{activeRec.recommendation_id} — {activeRec.title}</p>
              </div>
              <button type="button" onClick={() => setActiveRec(null)} className="text-slate-400 hover:text-slate-700 text-sm">
                Close
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block font-semibold mb-1">Decision</label>
                <select value={decision} onChange={(e) => setDecision(e.target.value)} className="w-full border rounded p-2">
                  <option value="ACCEPT">ACCEPT</option>
                  <option value="MODIFY">MODIFY</option>
                  <option value="DEFER">DEFER</option>
                  <option value="REJECT">REJECT</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold mb-1">Usefulness Rating (1-5)</label>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={rating}
                  onChange={(e) => setRating(e.target.value)}
                  className="w-full border rounded p-2"
                />
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs font-medium">
              <input type="checkbox" checked={accurate} onChange={(e) => setAccurate(e.target.checked)} />
              Identified root cause matches ground reality
            </label>

            {decision === "MODIFY" && (
              <div className="text-xs">
                <label className="block font-semibold mb-1">Modified Field Action</label>
                <textarea
                  rows={2}
                  value={modifiedAction}
                  onChange={(e) => setModifiedAction(e.target.value)}
                  className="w-full border rounded p-2"
                  required
                />
              </div>
            )}

            <div className="text-xs">
              <label className="block font-semibold mb-1">Officer Field Notes (Required for Audit Log)</label>
              <textarea
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Document local field feasibility, resource plan, or reason for modification..."
                className="w-full border rounded p-2"
                required
              />
            </div>

            {(decision === "ACCEPT" || decision === "MODIFY") && (
              <label className="flex items-center gap-2 text-xs font-medium text-emerald-800">
                <input
                  type="checkbox"
                  checked={createIntervention}
                  onChange={(e) => setCreateIntervention(e.target.checked)}
                />
                Launch tracked Preventive Intervention & start Before/After impact measurement
              </label>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setActiveRec(null)} className="px-3 py-1.5 text-xs border rounded">
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-1.5 text-xs font-semibold rounded bg-gov-navy text-white hover:bg-slate-800"
              >
                {submitting ? "Saving..." : "Submit Oversight Decision"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
