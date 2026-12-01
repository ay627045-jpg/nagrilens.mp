"use client";

import L from "leaflet";
import { useEffect, useMemo, useRef, useState } from "react";
import type { DistrictStatRow, Lang, MpGeoJson } from "@/lib/types";

type StatsMapMetric = "repeat_rate" | "reopen_rate" | "complaints_per_lakh" | "avg_close_days";

const BHOPAL_CENTER: [number, number] = [23.2599, 77.4126];
const MP_BOUNDS: L.LatLngBoundsExpression = [
  [21.05, 74.0],
  [26.9, 82.85],
];

const METRIC_LABELS: Record<StatsMapMetric, { label: string; fmt: (v: number) => string }> = {
  repeat_rate: { label: "Repeat Rate (%)", fmt: (v) => `${(v * 100).toFixed(1)}%` },
  reopen_rate: { label: "Reopen Rate (%)", fmt: (v) => `${(v * 100).toFixed(1)}%` },
  complaints_per_lakh: { label: "Complaints / Lakh Pop. (Synthetic)", fmt: (v) => v.toFixed(1) },
  avg_close_days: { label: "Avg Close Time (Days)", fmt: (v) => `${v.toFixed(1)}d` },
};

function colorForPercentile(val: number, sortedDesc: number[]): string {
  if (val <= 0 || sortedDesc.length === 0) return "#151d2e";
  const idx = sortedDesc.findIndex((x) => val >= x);
  const pct = (idx === -1 ? sortedDesc.length : idx + 1) / sortedDesc.length;
  if (pct <= 0.15) return "#e11d48";
  if (pct <= 0.4) return "#e69f00";
  if (pct <= 0.7) return "#56b4e9";
  return "#009e73";
}

export default function StatsChoroplethMap({
  districtStats,
  lang,
}: {
  districtStats: DistrictStatRow[];
  lang: Lang;
}) {
  const elRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);
  const [geojson, setGeojson] = useState<MpGeoJson | null>(null);
  const [metric, setMetric] = useState<StatsMapMetric>("repeat_rate");

  useEffect(() => {
    let active = true;
    fetch("/data/mp_districts.geojson")
      .then((res) => (res.ok ? (res.json() as Promise<MpGeoJson>) : null))
      .then((data) => {
        if (active && data) setGeojson(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!elRef.current || mapRef.current) return;
    const map = L.map(elRef.current, {
      center: BHOPAL_CENTER,
      zoom: 6.25,
      zoomSnap: 0.25,
      minZoom: 6.25,
      maxZoom: 10,
      maxBounds: MP_BOUNDS,
      maxBoundsViscosity: 1.0,
    });
    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      bounds: MP_BOUNDS,
      noWrap: true,
    }).addTo(map);
    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerRef.current = group;
    return () => {
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
    };
  }, []);

  const distLookup = useMemo(() => {
    const m = new Map<string, DistrictStatRow>();
    for (const d of districtStats) m.set(d.district, d);
    return m;
  }, [districtStats]);

  useEffect(() => {
    const group = layerRef.current;
    if (!group || !geojson) return;
    group.clearLayers();
    const sortedVals = districtStats
      .map((d) => d[metric])
      .filter((v) => v > 0)
      .sort((a, b) => b - a);

    L.geoJSON(geojson as unknown as GeoJSON.GeoJsonObject, {
      style: (feature) => {
        const name = String((feature?.properties as { district?: string } | undefined)?.district ?? "");
        const rec = distLookup.get(name);
        const val = rec ? rec[metric] : 0;
        return {
          fillColor: colorForPercentile(val, sortedVals),
          fillOpacity: rec ? 0.62 : 0.16,
          color: "#475569",
          weight: 1,
        };
      },
      onEachFeature: (feature, layer) => {
        const name = String((feature.properties as { district?: string }).district ?? "");
        const rec = distLookup.get(name);
        const valText = rec ? METRIC_LABELS[metric].fmt(rec[metric]) : "No synthetic sample";
        layer.bindTooltip(
          `<strong>${name} District</strong><br/>${METRIC_LABELS[metric].label}: ${valText}<br/>Grievances: ${rec ? rec.grievance_count.toLocaleString() : 0}`,
          { sticky: true },
        );
      },
    }).addTo(group);
  }, [distLookup, districtStats, geojson, metric]);

  return (
    <section className="card" aria-label="District statistics choropleth map">
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", alignItems: "center", marginBottom: "0.65rem" }}>
        <h2 style={{ margin: 0 }}>
          {lang === "hi" ? "ज़िला सांख्यिकी मानचित्र (म.प्र.)" : "District Statistics Map (Madhya Pradesh)"}
        </h2>
        <div>
          <label htmlFor="stats-map-metric" className="field-label" style={{ display: "inline", marginRight: "0.5rem" }}>
            {lang === "hi" ? "मीट्रिक:" : "Metric:"}
          </label>
          <select
            id="stats-map-metric"
            className="input-control"
            style={{ width: "auto", minWidth: "230px" }}
            value={metric}
            onChange={(e) => setMetric(e.target.value as StatsMapMetric)}
          >
            <option value="repeat_rate">Repeat Rate (%)</option>
            <option value="reopen_rate">Reopen Rate (%)</option>
            <option value="complaints_per_lakh">Complaints per Lakh (Synthetic Pop.)</option>
            <option value="avg_close_days">Avg Resolution Time (Days)</option>
          </select>
        </div>
      </div>
      <div
        ref={elRef}
        role="region"
        aria-label="Madhya Pradesh district statistics choropleth"
        style={{ height: "340px", width: "100%", borderRadius: "10px", border: "1px solid #2c3b59" }}
      />
    </section>
  );
}
