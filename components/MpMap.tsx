"use client";

import L from "leaflet";
import { useEffect, useMemo, useRef, useState } from "react";
import type { GeoPoint, Lang, MapMetric, MpGeoJson } from "@/lib/types";

interface MpMapProps {
  geoOverall: GeoPoint[];
  geoTimeseries: GeoPoint[];
  geojson?: MpGeoJson | null;
  lang: Lang;
  forcedDistrict: string | null;
}

const BHOPAL_CENTER: [number, number] = [23.2599, 77.4126];
const MP_BOUNDS: L.LatLngBoundsExpression = [
  [21.05, 74.0],
  [26.9, 82.85],
];

const METRIC_META: Record<MapMetric, { label: string; isRate: boolean }> = {
  repeat_rate: { label: "Repeat Rate", isRate: true },
  reopen_rate: { label: "Reopen Rate", isRate: true },
  grievance_count: { label: "Grievance Volume", isRate: false },
  alert_count: { label: "Emerging Alerts", isRate: false },
};

function getColor(metric: MapMetric, value: number, maxVal: number): string {
  const ratio = maxVal > 0 ? Math.min(1, value / maxVal) : 0;
  if (metric === "grievance_count") {
    if (ratio > 0.75) return "#2563eb";
    if (ratio > 0.5) return "#3b82f6";
    if (ratio > 0.25) return "#60a5fa";
    return value > 0 ? "#1e3a8a" : "#151d2e";
  }
  if (ratio > 0.75) return "#dc2626";
  if (ratio > 0.5) return "#ea580c";
  if (ratio > 0.25) return "#f59e0b";
  return value > 0 ? "#fde047" : "#151d2e";
}

function formatMetric(metric: MapMetric, val: number): string {
  return METRIC_META[metric].isRate ? `${(val * 100).toFixed(1)}%` : Math.round(val).toLocaleString();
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
  const [metric, setMetric] = useState<MapMetric>("repeat_rate");

  useEffect(() => {
    if (loadedGeojson) return;
    let active = true;
    fetch("/data/mp_districts.geojson")
      .then((res) => (res.ok ? (res.json() as Promise<MpGeoJson>) : null))
      .then((data) => {
        if (active && data) setLoadedGeojson(data);
      })
      .catch(() => {
        // Map still renders block circle markers & Bhopal HQ even if polygon fetch fails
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

  useEffect(() => {
    if (forcedDistrict !== null) {
      setDrillDistrict(forcedDistrict);
    }
  }, [forcedDistrict]);

  const activePeriod = periods[periodIdx] ?? "ALL";
  const activeRows = useMemo(() => {
    if (activePeriod === "ALL") return geoOverall;
    return geoTimeseries.filter((r) => r.period === activePeriod);
  }, [activePeriod, geoOverall, geoTimeseries]);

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

    // Highlight Bhopal as State HQ with permanent badge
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

  // Re-render choropleth + block markers when metric, period, or filters change
  useEffect(() => {
    const group = layersRef.current;
    if (!group) return;
    group.clearLayers();

    const distAgg = new Map<string, { sum: number; n: number; count: number }>();
    for (const r of activeRows) {
      const prev = distAgg.get(r.district) ?? { sum: 0, n: 0, count: 0 };
      prev.sum += r[metric];
      prev.n += 1;
      prev.count += r.grievance_count;
      distAgg.set(r.district, prev);
    }

    const distValue = (distName: string): number => {
      const rec = distAgg.get(distName);
      if (!rec) return 0;
      return METRIC_META[metric].isRate ? rec.sum / rec.n : rec.sum;
    };

    const maxDistVal = Math.max(
      METRIC_META[metric].isRate ? 0.5 : 1,
      ...Array.from(distAgg.keys()).map((k) => distValue(k)),
    );

    if (loadedGeojson) {
      const geoLayer = L.geoJSON(loadedGeojson as unknown as GeoJSON.GeoJsonObject, {
        style: (feature) => {
          const name = String((feature?.properties as { district?: string } | undefined)?.district ?? "");
          const val = distValue(name);
          const isSelected = drillDistrict === name;
          return {
            fillColor: getColor(metric, val, maxDistVal),
            fillOpacity: val > 0 ? 0.52 : 0.16,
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

    const maxRowCount = Math.max(1, ...activeRows.map((r) => r.grievance_count));
    const maxRowMetric = Math.max(METRIC_META[metric].isRate ? 0.5 : 1, ...activeRows.map((r) => r[metric]));

    for (const r of activeRows) {
      const radius = 5 + (r.grievance_count / maxRowCount) * 11;
      const color = getColor(metric, r[metric], maxRowMetric);
      L.circleMarker([r.lat, r.lon], {
        radius,
        color: "#0b0f19",
        weight: 1.2,
        fillColor: color,
        fillOpacity: 0.9,
      })
        .bindTooltip(
          `<strong>${r.block_ward}</strong> (${r.district})<br/>` +
            `Grievances: ${r.grievance_count.toLocaleString()}<br/>` +
            `${METRIC_META[metric].label}: ${formatMetric(metric, r[metric])}<br/>` +
            `Top Dept: ${r.top_department}<br/>` +
            `Top Issue: ${r.top_issue}`,
        )
        .on("click", () => setDrillDistrict(r.district))
        .addTo(group);
    }
  }, [activeRows, drillDistrict, loadedGeojson, metric]);

  const availableDistricts = useMemo(
    () => Array.from(new Set(activeRows.map((r) => r.district))).sort(),
    [activeRows],
  );

  const drillRows = useMemo(() => {
    const filtered = drillDistrict
      ? activeRows.filter((r) => r.district === drillDistrict)
      : activeRows;
    return [...filtered].sort((a, b) => b[metric] - a[metric]).slice(0, 20);
  }, [activeRows, drillDistrict, metric]);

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
              mapInstanceRef.current?.setView(BHOPAL_CENTER, 6.5);
            }}
          >
            {lang === "hi" ? "भोपाल मुख्यालय केंद्र" : "Reset to Bhopal HQ"}
          </button>
        </div>
      </div>

      <div
        ref={mapElRef}
        role="region"
        aria-label="Madhya Pradesh district choropleth map centered on Bhopal"
        style={{ height: "480px", width: "100%", borderRadius: "10px", border: "1px solid #2c3b59" }}
      />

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
            ? "मध्य प्रदेश पर लॉक (केंद्र: भोपाल 23.26°N, 77.41°E, ज़ूम 6.5)।"
            : "Locked to Madhya Pradesh (center: Bhopal 23.26°N, 77.41°E, zoom 6.5). Click any district or block marker to drill down."}
        </span>
        <div className="btn-row" aria-label="Map severity legend">
          <span className="pill badge-low">Low (&le;25%)</span>
          <span className="pill badge-medium">Moderate (25–75%)</span>
          <span className="pill badge-high">High (&gt;75%)</span>
          <span className="pill pill-synth">★ Bhopal - State HQ</span>
        </div>
      </div>

      <div style={{ marginTop: "0.75rem" }}>
        <h4 style={{ margin: "0 0 0.5rem" }}>
          Block / Ward Breakdown {drillDistrict ? `— ${drillDistrict}` : "(Top 20 Across MP)"}
        </h4>
        <div className="table-wrap" style={{ maxHeight: "260px" }}>
          <table>
            <thead>
              <tr>
                <th scope="col">District</th>
                <th scope="col">Block / Ward</th>
                <th scope="col">Count</th>
                <th scope="col">Repeat</th>
                <th scope="col">Reopen</th>
                <th scope="col">Alerts</th>
                <th scope="col">Top Dept</th>
                <th scope="col">Top Issue</th>
              </tr>
            </thead>
            <tbody>
              {drillRows.map((r) => (
                <tr key={`${r.district}-${r.block_ward}`}>
                  <td>{r.district}</td>
                  <td>{r.block_ward}</td>
                  <td>{r.grievance_count.toLocaleString()}</td>
                  <td>{(r.repeat_rate * 100).toFixed(1)}%</td>
                  <td>{(r.reopen_rate * 100).toFixed(1)}%</td>
                  <td>{r.alert_count}</td>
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
