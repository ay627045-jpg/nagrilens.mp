"use client";

import L from "leaflet";
import { useEffect, useMemo, useRef, useState } from "react";
import type { GeoPoint, Lang, MapMetric, MpGeoJson, SeverityTier } from "@/lib/types";

interface MpMapProps {
  geoOverall: GeoPoint[];
  geoTimeseries: GeoPoint[];
  geojson?: MpGeoJson | null;
  lang: Lang;
  forcedDistrict: string | null;
}

interface RankedGeoPoint extends GeoPoint {
  computedScore: number;
  computedTier: SeverityTier;
}

const BHOPAL_CENTER: [number, number] = [23.2599, 77.4126];
const MP_BOUNDS: L.LatLngBoundsExpression = [
  [21.05, 74.0],
  [26.9, 82.85],
];

const METRIC_META: Record<MapMetric, { label: string; isRate: boolean }> = {
  priority_score: { label: "Priority Score (0–100)", isRate: false },
  repeat_rate: { label: "Repeat Rate", isRate: true },
  reopen_rate: { label: "Reopen Rate", isRate: true },
  grievance_count: { label: "Grievance Volume", isRate: false },
  alert_count: { label: "Emerging Alerts", isRate: false },
};

// Colorblind-safe Okabe-Ito-derived severity colors (not all red!)
const TIER_COLORS: Record<SeverityTier, string> = {
  Critical: "#e11d48", // top 5% crimson + pulse
  High: "#e69f00", // amber-orange
  Medium: "#56b4e9", // sky blue
  Low: "#009e73", // teal-emerald
};

const TIER_RADIUS: Record<SeverityTier, number> = {
  Critical: 14,
  High: 11,
  Medium: 8,
  Low: 5.5,
};

function rankRows(rows: GeoPoint[]): RankedGeoPoint[] {
  if (rows.length === 0) return [];
  const rawList = rows.map((r) => {
    if (r.priority_score != null && r.severity_tier) {
      return { row: r, raw: r.priority_score };
    }
    const recencyFactor = 1 / (1 + (r.recency_days ?? 7) / 7);
    const raw =
      r.repeat_rate * r.grievance_count * Math.max(0.05, r.reopen_rate) * recencyFactor;
    return { row: r, raw };
  });
  const maxRaw = Math.max(1e-9, ...rawList.map((x) => x.raw));
  const scored = rawList.map(({ row, raw }) => ({
    ...row,
    computedScore:
      row.priority_score != null
        ? row.priority_score
        : Math.round((raw / maxRaw) * 1000) / 10,
    computedTier: (row.severity_tier ?? "Low") as SeverityTier,
  }));
  scored.sort((a, b) => b.computedScore - a.computedScore);

  const n = scored.length;
  const critCut = Math.max(1, Math.ceil(n * 0.05));
  const highCut = Math.max(critCut + 1, Math.ceil(n * 0.25));
  const medCut = Math.max(highCut + 1, Math.ceil(n * 0.6));

  return scored.map((item, idx) => ({
    ...item,
    computedTier:
      idx < critCut
        ? "Critical"
        : idx < highCut
          ? "High"
          : idx < medCut
            ? "Medium"
            : "Low",
  }));
}

function tierForValue(val: number, sortedDesc: number[]): SeverityTier {
  if (sortedDesc.length === 0 || val <= 0) return "Low";
  const idx = sortedDesc.findIndex((v) => val >= v);
  const rankPct = (idx === -1 ? sortedDesc.length : idx + 1) / sortedDesc.length;
  if (rankPct <= 0.1) return "Critical";
  if (rankPct <= 0.35) return "High";
  if (rankPct <= 0.65) return "Medium";
  return "Low";
}

function formatMetric(metric: MapMetric, val: number): string {
  if (metric === "priority_score") return `${val.toFixed(1)}/100`;
  return METRIC_META[metric].isRate ? `${(val * 100).toFixed(1)}%` : Math.round(val).toLocaleString();
}

function tierBadgeClass(tier: SeverityTier): string {
  if (tier === "Critical") return "pill badge-critical";
  if (tier === "High") return "pill badge-high";
  if (tier === "Medium") return "pill badge-medium";
  return "pill badge-low";
}

export default function MpMap({
  geoOverall,
  geoTimeseries,
  geojson: initialGeojson,
  lang,
  forcedDistrict,
}: MpMapProps) {
  const mapElRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);
  const layersRef = useRef<L.LayerGroup | null>(null);

  const [loadedGeojson, setLoadedGeojson] = useState<MpGeoJson | null>(initialGeojson ?? null);
  const [metric, setMetric] = useState<MapMetric>("priority_score");

  useEffect(() => {
    if (loadedGeojson) return;
    let active = true;
    fetch("/data/mp_districts.geojson")
      .then((res) => (res.ok ? (res.json() as Promise<MpGeoJson>) : null))
      .then((data) => {
        if (active && data) setLoadedGeojson(data);
      })
      .catch(() => {
        // Fallback: circle markers & Bhopal HQ still render without GeoJSON
      });
    return () => {
      active = false;
    };
  }, [loadedGeojson]);

  const periods = useMemo(() => {
    const uniq = Array.from(new Set(geoTimeseries.map((g) => g.period).filter(Boolean) as string[])).sort();
    return ["ALL", ...uniq];
  }, [geoTimeseries]);

  const [periodIdx, setPeriodIdx] = useState<number>(0);
  const [drillDistrict, setDrillDistrict] = useState<string>(forcedDistrict ?? "");
  const [selectedArea, setSelectedArea] = useState<RankedGeoPoint | null>(null);

  useEffect(() => {
    if (forcedDistrict !== null) {
      setDrillDistrict(forcedDistrict);
    }
  }, [forcedDistrict]);

  const activePeriod = periods[periodIdx] ?? "ALL";
  const rankedRows = useMemo(() => {
    const base =
      activePeriod === "ALL"
        ? geoOverall
        : geoTimeseries.filter((r) => r.period === activePeriod);
    return rankRows(base);
  }, [activePeriod, geoOverall, geoTimeseries]);

  const top10Areas = useMemo(() => rankedRows.slice(0, 10), [rankedRows]);

  const activeDetail = useMemo(() => {
    if (selectedArea) {
      return (
        rankedRows.find(
          (r) => r.district === selectedArea.district && r.block_ward === selectedArea.block_ward,
        ) ?? selectedArea
      );
    }
    return top10Areas[0] ?? null;
  }, [rankedRows, selectedArea, top10Areas]);

  // Initialize locked MP Leaflet map once
  useEffect(() => {
    if (!mapElRef.current || mapInstanceRef.current) return;

    const map = L.map(mapElRef.current, {
      center: BHOPAL_CENTER,
      zoom: 6.5,
      zoomSnap: 0.25,
      minZoom: 6.5,
      maxZoom: 12,
      maxBounds: MP_BOUNDS,
      maxBoundsViscosity: 1.0,
      worldCopyJump: false,
    });

    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      maxZoom: 18,
      bounds: MP_BOUNDS,
      noWrap: true,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);

    const hqIcon = L.divIcon({
      className: "bhopal-hq-icon",
      html: '<div class="bhopal-hq-badge" aria-label="Bhopal State HQ">★</div>',
      iconSize: [24, 24],
      iconAnchor: [12, 12],
    });
    L.marker(BHOPAL_CENTER, { icon: hqIcon, zIndexOffset: 1000 })
      .bindTooltip("Bhopal - State HQ", {
        permanent: true,
        direction: "right",
        offset: [10, 0],
        className: "hq-tooltip",
      })
      .on("click", () => setDrillDistrict("Bhopal"))
      .addTo(map);

    mapInstanceRef.current = map;
    layersRef.current = group;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      layersRef.current = null;
    };
  }, []);

  // Re-render choropleth + severity-ranked markers
  useEffect(() => {
    const group = layersRef.current;
    if (!group) return;
    group.clearLayers();

    const metricValue = (r: RankedGeoPoint): number =>
      metric === "priority_score" ? r.computedScore : r[metric];

    const distAgg = new Map<string, { sum: number; n: number; count: number }>();
    for (const r of rankedRows) {
      const prev = distAgg.get(r.district) ?? { sum: 0, n: 0, count: 0 };
      prev.sum += metricValue(r);
      prev.n += 1;
      prev.count += r.grievance_count;
      distAgg.set(r.district, prev);
    }

    const distValue = (distName: string): number => {
      const rec = distAgg.get(distName);
      if (!rec) return 0;
      return METRIC_META[metric].isRate || metric === "priority_score"
        ? rec.sum / rec.n
        : rec.sum;
    };

    const sortedDistVals = Array.from(distAgg.keys())
      .map((k) => distValue(k))
      .filter((v) => v > 0)
      .sort((a, b) => b - a);

    const sortedBlockVals = rankedRows
      .map((r) => metricValue(r))
      .filter((v) => v > 0)
      .sort((a, b) => b - a);

    if (loadedGeojson) {
      const geoLayer = L.geoJSON(loadedGeojson as unknown as GeoJSON.GeoJsonObject, {
        style: (feature) => {
          const name = String(
            (feature?.properties as { district?: string } | undefined)?.district ?? "",
          );
          const val = distValue(name);
          const tier = tierForValue(val, sortedDistVals);
          const isSelected = drillDistrict === name;
          return {
            fillColor: val > 0 ? TIER_COLORS[tier] : "#151d2e",
            fillOpacity: val > 0 ? 0.36 : 0.14,
            color: isSelected ? "#fbbf24" : "#475569",
            weight: isSelected ? 2.6 : 1,
          };
        },
        onEachFeature: (feature, layer) => {
          const name = String((feature.properties as { district?: string }).district ?? "");
          const rec = distAgg.get(name);
          const val = distValue(name);
          layer.bindTooltip(
            `<strong>${name} District</strong><br/>${METRIC_META[metric].label}: ${formatMetric(metric, val)}<br/>Grievances: ${rec ? rec.count.toLocaleString() : 0}`,
            { sticky: true },
          );
          layer.on("click", () => setDrillDistrict(name));
        },
      });
      geoLayer.addTo(group);
    }

    for (const r of rankedRows) {
      const displayTier: SeverityTier =
        metric === "priority_score"
          ? r.computedTier
          : tierForValue(metricValue(r), sortedBlockVals);
      const color = TIER_COLORS[displayTier];
      const radius = TIER_RADIUS[displayTier];

      if (displayTier === "Critical") {
        const pulseIcon = L.divIcon({
          className: "critical-pulse-icon",
          html: '<div class="critical-pulse-ring"></div>',
          iconSize: [28, 28],
          iconAnchor: [14, 14],
        });
        L.marker([r.lat, r.lon], { icon: pulseIcon, interactive: false }).addTo(group);
      }

      L.circleMarker([r.lat, r.lon], {
        radius,
        color: "#0b0f19",
        weight: 1.5,
        fillColor: color,
        fillOpacity: 0.92,
      })
        .bindTooltip(
          `<strong>${r.block_ward}</strong> (${r.district}) — <em>${displayTier}</em><br/>` +
            `Priority Score: ${r.computedScore.toFixed(1)}/100<br/>` +
            `Grievances: ${r.grievance_count.toLocaleString()} | Repeat: ${(r.repeat_rate * 100).toFixed(1)}%<br/>` +
            `Reopen: ${(r.reopen_rate * 100).toFixed(1)}% | Top: ${r.top_issue}`,
        )
        .on("mouseover", () => setSelectedArea(r))
        .on("click", () => {
          setDrillDistrict(r.district);
          setSelectedArea(r);
          mapInstanceRef.current?.setView([r.lat, r.lon], 9.5);
        })
        .addTo(group);
    }
  }, [drillDistrict, loadedGeojson, metric, rankedRows]);

  const availableDistricts = useMemo(
    () => Array.from(new Set(rankedRows.map((r) => r.district))).sort(),
    [rankedRows],
  );

  const drillRows = useMemo(() => {
    const filtered = drillDistrict
      ? rankedRows.filter((r) => r.district === drillDistrict)
      : rankedRows;
    return [...filtered]
      .sort((a, b) =>
        metric === "priority_score"
          ? b.computedScore - a.computedScore
          : b[metric] - a[metric],
      )
      .slice(0, 20);
  }, [drillDistrict, metric, rankedRows]);

  const focusArea = (r: RankedGeoPoint) => {
    setSelectedArea(r);
    setDrillDistrict(r.district);
    mapInstanceRef.current?.setView([r.lat, r.lon], 9.5);
  };

  return (
    <section className="card" aria-label="Madhya Pradesh geospatial hotspot map">
      <div className="controls-grid">
        <div>
          <label htmlFor="map-metric-select" className="field-label">
            {lang === "hi" ? "मानचित्र मीट्रिक" : "Map Metric"}
          </label>
          <select
            id="map-metric-select"
            className="input-control"
            value={metric}
            onChange={(e) => setMetric(e.target.value as MapMetric)}
          >
            <option value="priority_score">Priority Score (0–100 Severity)</option>
            <option value="repeat_rate">Repeat Rate</option>
            <option value="reopen_rate">Reopen Rate</option>
            <option value="grievance_count">Grievance Volume</option>
            <option value="alert_count">Emerging Alerts</option>
          </select>
        </div>

        <div>
          <label htmlFor="map-time-slider" className="field-label">
            {lang === "hi" ? "समय अवधि" : "Time Trend"}:{" "}
            <strong>{activePeriod === "ALL" ? "All Periods (Jun–Nov 2026)" : activePeriod}</strong>
          </label>
          <input
            id="map-time-slider"
            type="range"
            min={0}
            max={Math.max(0, periods.length - 1)}
            value={periodIdx}
            onChange={(e) => setPeriodIdx(Number(e.target.value))}
          />
        </div>

        <div>
          <label htmlFor="map-drill-select" className="field-label">
            {lang === "hi" ? "ज़िला ड्रिल-डाउन" : "District Drill-Down"}
          </label>
          <select
            id="map-drill-select"
            className="input-control"
            value={drillDistrict}
            onChange={(e) => setDrillDistrict(e.target.value)}
          >
            <option value="">All MP Districts (Click map or select)</option>
            {availableDistricts.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
        <div style={{ display: "flex", alignItems: "flex-end" }}>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setDrillDistrict("");
              setSelectedArea(null);
              mapInstanceRef.current?.setView(BHOPAL_CENTER, 6.5);
            }}
          >
            {lang === "hi" ? "भोपाल मुख्यालय केंद्र" : "Reset to Bhopal HQ"}
          </button>
        </div>
      </div>

      <div className="map-split-grid">
        <div
          ref={mapElRef}
          role="region"
          aria-label="Madhya Pradesh district choropleth map centered on Bhopal"
          style={{ height: "480px", width: "100%", borderRadius: "10px", border: "1px solid #2c3b59" }}
        />

        <aside className="top10-panel" aria-label="Top 10 Most Affected Areas">
          <h4 style={{ margin: "0 0 0.5rem" }}>
            {lang === "hi" ? "शीर्ष 10 सर्वाधिक प्रभावित क्षेत्र" : "Top 10 Most Affected Areas"}
          </h4>
          {top10Areas.map((r, idx) => {
            const isActive =
              activeDetail?.district === r.district && activeDetail?.block_ward === r.block_ward;
            return (
              <button
                key={`${r.district}-${r.block_ward}`}
                type="button"
                className="top10-item"
                aria-pressed={isActive}
                onClick={() => focusArea(r)}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: "0.4rem", alignItems: "center" }}>
                  <strong>
                    #{idx + 1} {r.district} / {r.block_ward}
                  </strong>
                  <span className={tierBadgeClass(r.computedTier)}>
                    {r.computedTier} ({r.computedScore.toFixed(0)})
                  </span>
                </div>
                <div className="muted-text" style={{ marginTop: "0.2rem" }}>
                  {r.top_department} &middot; {r.top_issue}
                </div>
              </button>
            );
          })}
        </aside>
      </div>

      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "0.5rem",
          marginTop: "0.55rem",
        }}
      >
        <span className="muted-text">
          {lang === "hi"
            ? "मध्य प्रदेश पर लॉक (भोपाल 23.26°N, 77.41°E, ज़ूम 6.5) — केवल शीर्ष 5% Critical पल्स करते हैं।"
            : "Locked to MP (Bhopal 23.26°N, 77.41°E, zoom 6.5) — Colorblind-safe scale; only Critical (top 5%) pulses."}
        </span>
        <div className="btn-row" aria-label="Map severity legend">
          <span className="pill badge-critical">Critical (Top 5%)</span>
          <span className="pill badge-high">High (Top 25%)</span>
          <span className="pill badge-medium">Medium</span>
          <span className="pill badge-low">Low</span>
          <span className="pill pill-synth">★ Bhopal - State HQ</span>
        </div>
      </div>

      {activeDetail && (
        <div
          className="card"
          aria-label="Selected area diagnostic detail card"
          style={{ marginTop: "0.75rem", background: "#0b0f19" }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
            <h4 style={{ margin: 0 }}>
              {lang === "hi" ? "क्षेत्र विवरण:" : "Area Detail:"} {activeDetail.district} /{" "}
              {activeDetail.block_ward}
            </h4>
            <div className="btn-row">
              <span className={tierBadgeClass(activeDetail.computedTier)}>
                {activeDetail.computedTier} &middot; Score {activeDetail.computedScore.toFixed(1)}/100
              </span>
              <span className="pill pill-shadow">
                Trend:{" "}
                {activeDetail.trend === "up"
                  ? "↑ Rising"
                  : activeDetail.trend === "down"
                    ? "↓ Declining"
                    : "→ Stable"}
              </span>
            </div>
          </div>

          <div className="kpi-grid" style={{ marginTop: "0.65rem", marginBottom: "0.5rem" }}>
            <div>
              <div className="muted-text">Complaints</div>
              <strong>{activeDetail.grievance_count.toLocaleString()}</strong>
            </div>
            <div>
              <div className="muted-text">Repeat Rate</div>
              <strong>{(activeDetail.repeat_rate * 100).toFixed(1)}%</strong>
            </div>
            <div>
              <div className="muted-text">Reopen Rate</div>
              <strong>{(activeDetail.reopen_rate * 100).toFixed(1)}%</strong>
            </div>
            <div>
              <div className="muted-text">Avg Resolution Time</div>
              <strong>
                {activeDetail.avg_close_days != null ? `${activeDetail.avg_close_days} days` : "—"}
              </strong>
            </div>
          </div>

          <div className="muted-text">
            <strong>Top 3 Issues:</strong>{" "}
            {(activeDetail.top_issues && activeDetail.top_issues.length > 0
              ? activeDetail.top_issues
              : [activeDetail.top_issue]
            ).join(" · ")}
          </div>
        </div>
      )}

      <div style={{ marginTop: "0.75rem" }}>
        <h4 style={{ margin: "0 0 0.5rem" }}>
          Block / Ward Severity Breakdown {drillDistrict ? `— ${drillDistrict}` : "(Top 20 Across MP)"}
        </h4>
        <div className="table-wrap" style={{ maxHeight: "260px" }}>
          <table>
            <thead>
              <tr>
                <th scope="col">Severity</th>
                <th scope="col">Score</th>
                <th scope="col">District</th>
                <th scope="col">Block / Ward</th>
                <th scope="col">Count</th>
                <th scope="col">Repeat</th>
                <th scope="col">Reopen</th>
                <th scope="col">Avg Close</th>
                <th scope="col">Top Dept</th>
                <th scope="col">Top Issue</th>
              </tr>
            </thead>
            <tbody>
              {drillRows.map((r) => (
                <tr key={`${r.district}-${r.block_ward}`}>
                  <td>
                    <span className={tierBadgeClass(r.computedTier)}>{r.computedTier}</span>
                  </td>
                  <td>{r.computedScore.toFixed(1)}</td>
                  <td>{r.district}</td>
                  <td>
                    <button
                      type="button"
                      className="btn"
                      style={{ padding: "0.15rem 0.45rem", fontSize: "0.78rem" }}
                      onClick={() => focusArea(r)}
                    >
                      {r.block_ward}
                    </button>
                  </td>
                  <td>{r.grievance_count.toLocaleString()}</td>
                  <td>{(r.repeat_rate * 100).toFixed(1)}%</td>
                  <td>{(r.reopen_rate * 100).toFixed(1)}%</td>
                  <td>{r.avg_close_days != null ? `${r.avg_close_days}d` : "—"}</td>
                  <td>{r.top_department}</td>
                  <td>{r.top_issue}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
