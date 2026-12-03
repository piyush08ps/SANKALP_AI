import React from "react";
import { FileCheck2 } from "lucide-react";

export default function AuditLogsPanel({ logs = [] }) {
  return (
    <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm overflow-x-auto">
      <div className="flex items-center gap-2 mb-4">
        <FileCheck2 className="w-5 h-5 text-gov-navy" />
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            Immutable Governance & Privacy Audit Logs
          </h3>
          <p className="text-xs text-slate-500">
            Append-only log of RBAC sessions, PII redaction runs, officer oversight decisions, and ML pipeline executions.
          </p>
        </div>
      </div>

      <table className="w-full text-xs text-left">
        <thead className="bg-slate-100 text-slate-700 uppercase">
          <tr>
            <th className="p-2.5">Audit ID</th>
            <th className="p-2.5">Timestamp (UTC)</th>
            <th className="p-2.5">Actor</th>
            <th className="p-2.5">Role</th>
            <th className="p-2.5">Action</th>
            <th className="p-2.5">Resource</th>
            <th className="p-2.5">Details</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {logs.map((l) => (
            <tr key={l.audit_id} className="hover:bg-slate-50">
              <td className="p-2.5 font-mono">#{l.audit_id}</td>
              <td className="p-2.5 font-mono text-[11px]">{l.created_at}</td>
              <td className="p-2.5 font-semibold">{l.actor_username}</td>
              <td className="p-2.5">{l.actor_role}</td>
              <td className="p-2.5">
                <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-900 font-semibold">{l.action_type}</span>
              </td>
              <td className="p-2.5">{l.resource_type}{l.resource_id ? ` (${l.resource_id})` : ""}</td>
              <td className="p-2.5 font-mono text-[11px] text-slate-600">{JSON.stringify(l.details)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
