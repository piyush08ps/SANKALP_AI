import React from "react";
import { ShieldAlert } from "lucide-react";

export default function DisclaimerBanner() {
  return (
    <div className="bg-amber-50 border-b border-amber-200 px-4 py-2 text-xs text-amber-950 flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-2 font-medium">
        <ShieldAlert className="w-4 h-4 text-amber-700 shrink-0" />
        <span>
          <strong>SYNTHETIC / DE-IDENTIFIED DEMO DATA:</strong> Simulated MP CM Helpline 181 records for preventive governance prototyping — NOT real government statistics.
        </span>
      </div>
      <span className="text-[11px] bg-amber-100 border border-amber-300 rounded px-2 py-0.5 font-semibold">
        Human-in-the-Loop Advisory Only • No Automated Adverse Action
      </span>
    </div>
  );
}
