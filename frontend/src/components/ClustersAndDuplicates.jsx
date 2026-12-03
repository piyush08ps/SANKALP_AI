import React from "react";
import { Layers, GitMerge } from "lucide-react";

export default function ClustersAndDuplicates({ clusters = [], duplicates = [] }) {
  return (
    <div className="space-y-6">
      <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <Layers className="w-5 h-5 text-gov-navy" />
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Unsupervised Root-Cause Clusters (Bilingual c-TF-IDF + Semantic Embeddings)
            </h3>
            <p className="text-xs text-slate-500">
              Systemic service-delivery bottlenecks grouped across Hindi, Hinglish, and English complaints.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {clusters.map((c) => (
            <div key={c.cluster_id} className="border border-slate-200 rounded-lg p-4 hover:border-slate-300 bg-slate-50/50">
              <div className="flex items-start justify-between gap-2 mb-2">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wide text-blue-800 bg-blue-100 px-2 py-0.5 rounded">
                    Cluster #{c.cluster_id} • {c.department_code}
                  </span>
                  <h4 className="text-sm font-semibold text-slate-900 mt-1.5">{c.cluster_label}</h4>
                </div>
                <span className="text-xs font-bold px-2 py-1 rounded bg-red-50 text-red-700 border border-red-200 shrink-0">
                  Severity {c.severity_score}
                </span>
              </div>

              <p className="text-xs text-slate-600 mb-3">{c.root_cause_summary}</p>

              <div className="flex flex-wrap gap-1.5 mb-3">
                {(c.top_keywords || []).map((kw) => (
                  <span key={kw} className="text-[11px] bg-white border border-slate-200 px-2 py-0.5 rounded text-slate-700">
                    {kw}
                  </span>
                ))}
              </div>

              <div className="grid grid-cols-3 gap-2 text-center text-xs bg-white border border-slate-200 rounded p-2">
                <div>
                  <div className="text-slate-500">Volume</div>
                  <div className="font-bold text-slate-900">{c.grievance_count}</div>
                </div>
                <div>
                  <div className="text-slate-500">Repeat Rate</div>
                  <div className="font-bold text-amber-700">{(c.repeat_rate * 100).toFixed(1)}%</div>
                </div>
                <div>
                  <div className="text-slate-500">Avg Resolution</div>
                  <div className="font-bold text-slate-900">{c.avg_resolution_days ?? "N/A"} d</div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm overflow-x-auto">
        <div className="flex items-center gap-2 mb-3">
          <GitMerge className="w-5 h-5 text-amber-700" />
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Semantic & Spatio-Temporal Duplicate Links ({duplicates.length})
            </h3>
            <p className="text-xs text-slate-500">
              Flagged for unified field resolution — never auto-closed without citizen verification.
            </p>
          </div>
        </div>

        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-700 uppercase">
            <tr>
              <th className="p-2.5">Group</th>
              <th className="p-2.5">Source ID</th>
              <th className="p-2.5">Matched ID</th>
              <th className="p-2.5">District / Dept</th>
              <th className="p-2.5">Cosine Sim</th>
              <th className="p-2.5">Geo / Time</th>
              <th className="p-2.5">Explanation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {duplicates.slice(0, 20).map((d, idx) => (
              <tr key={`${d.source_grievance_id}-${d.target_grievance_id}-${idx}`} className="hover:bg-slate-50">
                <td className="p-2.5 font-mono font-semibold text-blue-800">{d.duplicate_group_id}</td>
                <td className="p-2.5 font-mono">{d.source_grievance_id}</td>
                <td className="p-2.5 font-mono">{d.target_grievance_id}</td>
                <td className="p-2.5">{d.district_name} ({d.department_code})</td>
                <td className="p-2.5 font-semibold text-emerald-700">{(d.semantic_similarity * 100).toFixed(1)}%</td>
                <td className="p-2.5">{d.geo_distance_km} km / {d.time_delta_hours}h</td>
                <td className="p-2.5 text-slate-600">{d.explanation}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
