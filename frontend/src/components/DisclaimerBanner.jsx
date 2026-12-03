import React from "react";
import { ShieldAlert } from "lucide-react";

export default function DisclaimerBanner({ dark = false }) {
  return (
    <div
      className={
        dark
          ? "relative z-20 bg-amber-500/10 border-b border-amber-400/20 backdrop-blur-md px-4 py-1.5 text-[11px] text-amber-100 flex flex-wrap items-center justify-between gap-2"
          : "relative z-20 bg-amber-50/90 border-b border-amber-200/80 backdrop-blur-md px-4 py-1.5 text-[11px] text-amber-950 flex flex-wrap items-center justify-between gap-2"
      }
    >
      <div className="flex items-center gap-2 font-medium">
        <ShieldAlert className={`w-3.5 h-3.5 shrink-0 ${dark ? "text-amber-300" : "text-amber-700"}`} />
        <span>
          <strong>Synthetic Demo Data:</strong> Simulated MP CM Helpline 181 records — not real citizen data.
        </span>
      </div>
      <span
        className={`text-[10px] rounded-full px-2.5 py-0.5 font-semibold border ${
          dark
            ? "bg-amber-400/15 border-amber-300/30 text-amber-200"
            : "bg-amber-100/90 border-amber-300/80 text-amber-900"
        }`}
      >
        Advisory Only • Human Oversight Required
      </span>
    </div>
  );
}
