"use client";

import { STRINGS } from "@/lib/i18n";
import type { GeoPoint, InterventionRecord, Lang, OverviewMetrics } from "@/lib/types";

interface KpiGridProps {
  lang: Lang;
  overview: OverviewMetrics;
  geoRows: GeoPoint[];
  alertsCount: number;
  interventions: InterventionRecord[];
}

export function KpiGrid({ lang, overview, geoRows, alertsCount, interventions }: KpiGridProps) {
  const s = STRINGS[lang];
  const totalG = geoRows.reduce((acc, r) => acc + r.grievance_count, 0);
  const repeatRate = totalG
    ? geoRows.reduce((acc, r) => acc + r.repeat_rate * r.grievance_count, 0) / totalG
    : 0;
  const reopenRate = totalG
    ? geoRows.reduce((acc, r) => acc + r.reopen_rate * r.grievance_count, 0) / totalG
    : 0;

  const accepted = interventions.filter(
    (iv) => iv.officer_decision === "accepted" || iv.officer_decision === "edited",
  ).length;
  const closed = interventions.filter((iv) => iv.action_status === "closed").length;
  const closedPct = accepted ? Math.round((closed / accepted) * 100) : 0;
  const d = overview.deltas || {};

  const cards = [
    {
      label: s.kpis.total,
      value: totalG.toLocaleString(),
      delta: d.grievances_pct !== undefined ? `${d.grievances_pct >= 0 ? "+" : ""}${d.grievances_pct}% vs 30d` : "",
    },
    {
      label: s.kpis.repeat,
      value: `${(repeatRate * 100).toFixed(1)}%`,
      delta: d.repeat_rate_pp !== undefined ? `${d.repeat_rate_pp >= 0 ? "+" : ""}${d.repeat_rate_pp} pp vs 30d` : "",
    },
    {
      label: s.kpis.reopen,
      value: `${(reopenRate * 100).toFixed(1)}%`,
      delta: d.reopen_rate_pp !== undefined ? `${d.reopen_rate_pp >= 0 ? "+" : ""}${d.reopen_rate_pp} pp vs 30d` : "",
    },
    {
      label: s.kpis.closeVsSla,
      value: `${overview.avg_close_days.toFixed(1)}d / ${overview.sla_target_days.toFixed(0)}d`,
      delta: d.avg_close_diff !== undefined ? `${d.avg_close_diff >= 0 ? "+" : ""}${d.avg_close_diff}d vs 30d` : "",
    },
    {
      label: s.kpis.alerts,
      value: String(alertsCount),
      delta: d.alerts_diff !== undefined ? `${d.alerts_diff >= 0 ? "+" : ""}${d.alerts_diff} vs 30d` : "",
    },
    {
      label: s.kpis.actionsClosed,
      value: `${closedPct}%`,
      delta: `${closed}/${accepted} closed`,
    },
  ];

  return (
    <section className="kpi-grid" aria-label="Key performance indicators">
      {cards.map((c) => (
        <article key={c.label} className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">{c.label}</div>
          <div className="kpi-val">{c.value}</div>
          <div className="kpi-delta">{c.delta}</div>
        </article>
      ))}
    </section>
  );
}
