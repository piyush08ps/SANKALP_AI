import React from "react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Tooltip,
  Legend,
  Filler,
} from "chart.js";
import { Line, Bar, Doughnut } from "react-chartjs-2";

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Tooltip,
  Legend,
  Filler
);

export default function OverviewCharts({ weeklyTrend = [], departmentBreakdown = [], languageBreakdown = {} }) {
  const trendData = {
    labels: weeklyTrend.map((w) => w.week_start),
    datasets: [
      {
        label: "Total Grievances",
        data: weeklyTrend.map((w) => w.total),
        borderColor: "#0F2942",
        backgroundColor: "rgba(15, 41, 66, 0.12)",
        fill: true,
        tension: 0.3,
      },
      {
        label: "Repeat Grievances",
        data: weeklyTrend.map((w) => w.repeats),
        borderColor: "#DC2626",
        backgroundColor: "rgba(220, 38, 38, 0.10)",
        fill: true,
        tension: 0.3,
      },
    ],
  };

  const deptData = {
    labels: departmentBreakdown.map((d) => d.department_code),
    datasets: [
      {
        label: "Non-Repeat",
        data: departmentBreakdown.map((d) => Math.max(0, d.total - d.repeats)),
        backgroundColor: "#1E40AF",
      },
      {
        label: "Repeat Filings",
        data: departmentBreakdown.map((d) => d.repeats),
        backgroundColor: "#F59E0B",
      },
    ],
  };

  const langLabels = {
    hi: "Hindi (Devanagari)",
    "hi-en": "Hinglish (Mixed)",
    en: "English",
  };
  const langKeys = Object.keys(languageBreakdown);
  const langData = {
    labels: langKeys.map((k) => langLabels[k] || k),
    datasets: [
      {
        data: langKeys.map((k) => languageBreakdown[k]),
        backgroundColor: ["#0F2942", "#D97706", "#047857"],
        borderWidth: 1,
      },
    ],
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      <div className="lg:col-span-6 glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:shadow-md transition-shadow">
        <h3 className="text-sm font-semibold text-slate-800 mb-3">
          Weekly Volume vs. Repeats
        </h3>
        <div className="h-64">
          <Line
            data={trendData}
            options={{
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { position: "bottom" } },
              scales: { y: { beginAtZero: true } },
            }}
          />
        </div>
      </div>

      <div className="lg:col-span-4 glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:shadow-md transition-shadow">
        <h3 className="text-sm font-semibold text-slate-800 mb-3">
          Department Burden
        </h3>
        <div className="h-64">
          <Bar
            data={deptData}
            options={{
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { position: "bottom" } },
              scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } },
            }}
          />
        </div>
      </div>

      <div className="lg:col-span-2 glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:shadow-md transition-shadow">
        <h3 className="text-sm font-semibold text-slate-800 mb-3">Language Mix</h3>
        <div className="h-64 flex items-center justify-center">
          <Doughnut
            data={langData}
            options={{
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { position: "bottom" } },
            }}
          />
        </div>
      </div>
    </div>
  );
}
