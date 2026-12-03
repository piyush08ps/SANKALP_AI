import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";

const TIER_COLORS = {
  CRITICAL: "#DC2626",
  HIGH: "#D97706",
  MODERATE: "#0284C7",
  LOW: "#059669",
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function buildHotspotHtml(h, color) {
  const district = escapeHtml(h.district_name);
  const block = escapeHtml(h.block_name);
  const dept = escapeHtml(h.department_code);
  const tier = escapeHtml(h.hotspot_tier);
  const rootCause = escapeHtml(h.top_root_cause);
  const repeatPct = ((Number(h.repeat_rate) || 0) * 100).toFixed(1);

  return `
    <div style="font-family:sans-serif;font-size:12px;min-width:225px;max-width:290px;white-space:normal;line-height:1.4;">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:5px;">
        <span style="font-weight:700;color:#0F2942;">${district} — ${block}</span>
        <span style="background:${color};color:#fff;font-size:10px;font-weight:700;padding:1px 6px;border-radius:9999px;">${tier}</span>
      </div>
      <div><b>Dept:</b> ${dept} &nbsp;|&nbsp; <b>Gi* Z:</b> ${escapeHtml(h.gi_star_zscore)}</div>
      <div><b>Grievances:</b> ${escapeHtml(h.total_grievances)} &nbsp;|&nbsp; <b>Repeats:</b> ${escapeHtml(h.repeat_grievances)} (${repeatPct}%)</div>
      <div style="color:#64748B;font-size:11px;margin-top:2px;"><b>Coords:</b> ${escapeHtml(h.latitude)}, ${escapeHtml(h.longitude)}</div>
      <div style="margin-top:5px;padding-top:4px;border-top:1px solid #E2E8F0;color:#334155;">
        <b>Root Cause:</b> ${rootCause}
      </div>
    </div>
  `;
}

export default function HotspotMap({ hotspots = [] }) {
  const mapRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const layerGroupRef = useRef(null);
  const [tierFilter, setTierFilter] = useState("ALL");
  const [hoveredHotspot, setHoveredHotspot] = useState(null);

  const filtered = useMemo(
    () =>
      tierFilter === "ALL"
        ? hotspots
        : hotspots.filter((h) => h.hotspot_tier === tierFilter),
    [hotspots, tierFilter]
  );

  useEffect(() => {
    if (!mapRef.current || mapInstanceRef.current) return;

    const map = L.map(mapRef.current).setView([23.4733, 77.947], 6);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    layerGroupRef.current = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group) return;
    group.clearLayers();
    setHoveredHotspot(null);

    filtered.forEach((h) => {
      const lat = Number(h.latitude);
      const lng = Number(h.longitude);
      if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;

      const color = TIER_COLORS[h.hotspot_tier] || "#0284C7";
      const baseRadius = Math.min(22, Math.max(7, 5 + (Number(h.total_grievances) || 0) * 0.55));
      const marker = L.circleMarker([lat, lng], {
        radius: baseRadius,
        color,
        fillColor: color,
        fillOpacity: 0.55,
        weight: 2,
      });

      const detailsHtml = buildHotspotHtml(h, color);
      marker.bindTooltip(detailsHtml, {
        direction: "auto",
        opacity: 0.97,
        offset: [0, -6],
      });
      marker.bindPopup(detailsHtml);

      marker.on("mouseover", () => {
        marker.setStyle({
          weight: 3,
          fillOpacity: 0.85,
          radius: baseRadius + 3,
        });
        marker.bringToFront();
        setHoveredHotspot(h);
      });

      marker.on("mouseout", () => {
        marker.setStyle({
          weight: 2,
          fillOpacity: 0.55,
          radius: baseRadius,
        });
        setHoveredHotspot((current) => (current === h ? null : current));
      });

      marker.addTo(group);
    });
  }, [filtered]);

  return (
    <div className="space-y-4">
      <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Geospatial Hotspot Map
            </h3>
            <p className="text-xs text-slate-500">
              Hover any circle to inspect hotspot metrics; click to pin details.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            {["ALL", "CRITICAL", "HIGH", "MODERATE", "LOW"].map((tier) => (
              <button
                key={tier}
                onClick={() => setTierFilter(tier)}
                className={`px-3 py-1.5 rounded-full font-semibold border transition-all ${
                  tierFilter === tier
                    ? "bg-gov-navy text-white border-gov-navy shadow-sm"
                    : "bg-white/90 text-slate-700 border-slate-300 hover:bg-slate-50"
                }`}
              >
                {tier}
              </button>
            ))}
          </div>
        </div>

        <div ref={mapRef} className="w-full h-[430px] rounded-xl border border-slate-200/80 overflow-hidden shadow-inner" />

        <div className="bg-white/80 border border-slate-200/80 rounded-xl px-3.5 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2 min-h-[44px] transition-all">
          {hoveredHotspot ? (
            <>
              <div className="flex flex-wrap items-center gap-2 animate-fade-slide">
                <span className="relative flex h-2 w-2">
                  <span
                    className="animate-ping absolute inline-flex h-full w-full rounded-full opacity-75"
                    style={{ backgroundColor: TIER_COLORS[hoveredHotspot.hotspot_tier] || "#64748B" }}
                  />
                  <span
                    className="relative inline-flex rounded-full h-2 w-2"
                    style={{ backgroundColor: TIER_COLORS[hoveredHotspot.hotspot_tier] || "#64748B" }}
                  />
                </span>
                <span
                  className="px-2 py-0.5 rounded-full text-[11px] font-semibold text-white"
                  style={{ backgroundColor: TIER_COLORS[hoveredHotspot.hotspot_tier] || "#64748B" }}
                >
                  {hoveredHotspot.hotspot_tier}
                </span>
                <span className="font-semibold text-slate-900">
                  {hoveredHotspot.district_name} — {hoveredHotspot.block_name}
                </span>
                <span className="text-slate-600">
                  • Dept: <strong>{hoveredHotspot.department_code}</strong>
                  {" "}• Grievances: <strong>{hoveredHotspot.total_grievances}</strong>
                  {" "}• Repeats: <strong>{hoveredHotspot.repeat_grievances}</strong> ({((Number(hoveredHotspot.repeat_rate) || 0) * 100).toFixed(1)}%)
                  {" "}• Gi* Z: <strong>{hoveredHotspot.gi_star_zscore}</strong>
                </span>
              </div>
              <div className="text-slate-700 animate-fade-slide">
                <strong>Root Cause:</strong> {hoveredHotspot.top_root_cause}
              </div>
            </>
          ) : (
            <span className="text-slate-500">
              Hover over a hotspot marker on the map to preview district, block, repeat rate, and root cause.
            </span>
          )}
        </div>
      </div>

      <div className="glass-card rounded-2xl border border-slate-200/80 p-5 shadow-sm overflow-x-auto">
        <h4 className="text-sm font-semibold text-slate-800 mb-3">
          Top Block-Level Hotspots ({filtered.length})
        </h4>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-700 uppercase">
            <tr>
              <th className="p-2.5">District / Block</th>
              <th className="p-2.5">Department</th>
              <th className="p-2.5">Tier</th>
              <th className="p-2.5">Volume</th>
              <th className="p-2.5">Repeat Rate</th>
              <th className="p-2.5">Gi* Z-Score</th>
              <th className="p-2.5">Primary Root Cause</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.slice(0, 15).map((h, i) => (
              <tr key={`${h.district_name}-${h.block_name}-${h.department_code}-${i}`} className="hover:bg-slate-50">
                <td className="p-2.5 font-medium text-slate-900">
                  {h.district_name} <span className="text-slate-500">/ {h.block_name}</span>
                </td>
                <td className="p-2.5">{h.department_code}</td>
                <td className="p-2.5">
                  <span
                    className="px-2 py-0.5 rounded-full text-[11px] font-semibold text-white"
                    style={{ backgroundColor: TIER_COLORS[h.hotspot_tier] || "#64748B" }}
                  >
                    {h.hotspot_tier}
                  </span>
                </td>
                <td className="p-2.5 font-semibold">{h.total_grievances}</td>
                <td className="p-2.5">{(h.repeat_rate * 100).toFixed(1)}%</td>
                <td className="p-2.5 font-mono">{h.gi_star_zscore}</td>
                <td className="p-2.5 text-slate-600">{h.top_root_cause}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
