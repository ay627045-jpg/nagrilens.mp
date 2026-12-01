"use client";

import { useState } from "react";
import { PriorityBadge } from "@/components/GuardrailBanner";
import { ClusterSparkline } from "@/components/SvgCharts";
import { formatClusterSummary, rcLabel, STRINGS } from "@/lib/i18n";
import type { Lang, RootCauseCluster } from "@/lib/types";

export function ClustersView({ clusters, lang }: { clusters: RootCauseCluster[]; lang: Lang }) {
  const [selectedId, setSelectedId] = useState<string>(clusters[0]?.id ?? "");
  const [rcFilter, setRcFilter] = useState<string>("All");

  const filtered = clusters.filter((c) => rcFilter === "All" || c.root_cause_type === rcFilter);
  const active = filtered.find((c) => c.id === selectedId) ?? filtered[0];

  if (!clusters.length) {
    return <div className="card">{STRINGS[lang].noData}</div>;
  }

  return (
    <section aria-label="Root-cause clusters">
      <div className="card">
        <div className="controls-grid">
          <div>
            <label htmlFor="cl-rc-filter" className="field-label">Root-Cause Taxonomy</label>
            <select
              id="cl-rc-filter"
              className="input-control"
              value={rcFilter}
              onChange={(e) => setRcFilter(e.target.value)}
            >
              <option value="All">All Root Causes</option>
              {Object.keys(STRINGS[lang].rootCauses).map((rc) => (
                <option key={rc} value={rc}>{rcLabel(rc, lang)}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="cl-select" className="field-label">Inspect Cluster ({filtered.length})</label>
            <select
              id="cl-select"
              className="input-control"
              value={active?.id ?? ""}
              onChange={(e) => setSelectedId(e.target.value)}
            >
              {filtered.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.id} — {c.district} / {c.block_ward} ({rcLabel(c.root_cause_type, lang)}, {(c.repeat_rate * 100).toFixed(0)}% repeat)
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {active && (
        <article className="card">
          <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
            <h3 style={{ margin: 0 }}>
              {active.id} — {active.block_ward}, {active.district} ({active.department})
            </h3>
            <div className="btn-row">
              <PriorityBadge tier={active.repeat_rate >= 0.45 ? "High" : "Medium"} />
              <span className="pill pill-review">🧑‍⚖️ {STRINGS[lang].humanReview}</span>
              <span className="pill pill-shadow">Confidence: {active.root_cause_confidence.toFixed(2)}</span>
            </div>
          </div>

          <p style={{ margin: "0.7rem 0 0.3rem" }}>{formatClusterSummary(active, lang)}</p>
          <p className="muted-text" style={{ marginTop: 0 }}>
            <strong>{lang === "hi" ? "यह कारण क्यों?" : "Why this cause?"}</strong>{" "}
            {active.root_cause_reasoning}
          </p>

          <div className="btn-row" style={{ marginBottom: "0.85rem" }}>
            {active.top_terms.map((term) => (
              <code key={term} className="pill pill-shadow">{term}</code>
            ))}
          </div>

          <ClusterSparkline points={active.weekly_trend ?? []} />

          <h4 style={{ margin: "0.9rem 0 0.4rem" }}>3 Redacted Example Complaints (Zero Individual PII)</h4>
          {active.example_redacted_texts.slice(0, 3).map((txt, idx) => (
            <div key={idx} className="sample-box">
              [{idx + 1}] {txt}
            </div>
          ))}
        </article>
      )}
    </section>
  );
}
