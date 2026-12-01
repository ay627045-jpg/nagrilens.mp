"use client";

import type { ImpactSeriesPoint, WeeklyTrendPoint } from "@/lib/types";

export function ClusterSparkline({ points }: { points: WeeklyTrendPoint[] }) {
  if (!points.length) {
    return <p className="muted-text">No weekly trend series available.</p>;
  }
  const width = 520;
  const height = 160;
  const pad = 24;
  const maxY = Math.max(1, ...points.map((p) => p.count));
  const stepX = points.length > 1 ? (width - pad * 2) / (points.length - 1) : 0;

  const toCoords = (vals: number[]) =>
    vals
      .map((v, i) => {
        const x = pad + i * stepX;
        const y = height - pad - (v / maxY) * (height - pad * 2);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

  const totalLine = toCoords(points.map((p) => p.count));
  const repeatLine = toCoords(points.map((p) => p.repeat_count));

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      style={{ width: "100%", height: "160px", background: "#0b0f19", borderRadius: "8px", border: "1px solid #2c3b59" }}
      role="img"
      aria-label="Weekly complaint and repeat trend sparkline"
    >
      <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} stroke="#334155" strokeWidth="1" />
      <polyline fill="none" stroke="#60a5fa" strokeWidth="2.5" points={totalLine} />
      <polyline fill="none" stroke="#f87171" strokeWidth="2.5" points={repeatLine} />
      <text x={pad} y={14} fill="#93c5fd" fontSize="11">
        Blue: Total ({points[0].week_start} – {points[points.length - 1].week_start})
      </text>
      <text x={width - 130} y={14} fill="#fca5a5" fontSize="11">
        Red: Repeat
      </text>
    </svg>
  );
}

export function ImpactLineChart({ series }: { series: ImpactSeriesPoint[] }) {
  if (!series.length) {
    return <p className="muted-text">No weekly series available for DiD comparison.</p>;
  }
  const width = 640;
  const height = 220;
  const pad = 32;
  const maxY = Math.max(0.25, ...series.flatMap((s) => [s.treated_repeat_rate, s.control_repeat_rate]));
  const stepX = series.length > 1 ? (width - pad * 2) / (series.length - 1) : 0;

  const toCoords = (vals: number[]) =>
    vals
      .map((v, i) => {
        const x = pad + i * stepX;
        const y = height - pad - (v / maxY) * (height - pad * 2);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

  const treatedLine = toCoords(series.map((s) => s.treated_repeat_rate));
  const controlLine = toCoords(series.map((s) => s.control_repeat_rate));

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      style={{ width: "100%", height: "220px", background: "#0b0f19", borderRadius: "8px", border: "1px solid #2c3b59" }}
      role="img"
      aria-label="Treated block versus control wards repeat complaint rate over time"
    >
      <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} stroke="#334155" strokeWidth="1" />
      <line x1={pad} y1={pad} x2={pad} y2={height - pad} stroke="#334155" strokeWidth="1" />
      <polyline fill="none" stroke="#34d399" strokeWidth="2.8" points={treatedLine} />
      <polyline fill="none" stroke="#94a3b8" strokeWidth="2.2" strokeDasharray="5 4" points={controlLine} />
      <text x={pad + 8} y={18} fill="#6ee7b7" fontSize="12">
        Solid Green: Treated Block
      </text>
      <text x={pad + 190} y={18} fill="#cbd5e1" fontSize="12">
        Dashed Slate: Matched Control Wards
      </text>
      <text x={4} y={pad + 4} fill="#94a3b8" fontSize="10">
        {Math.round(maxY * 100)}%
      </text>
      <text x={10} y={height - pad} fill="#94a3b8" fontSize="10">
        0%
      </text>
    </svg>
  );
}
