"use client";

import { useState } from "react";
import { ImpactLineChart } from "@/components/SvgCharts";
import { WhatIfPanel } from "@/components/WhatIfPanel";
import type {
  EvaluationSummary,
  ImpactAnalysis,
  InterventionRecord,
  Lang,
  RootCauseCluster,
} from "@/lib/types";

export function ImpactView({
  interventions,
  impacts,
  clusters,
  evaluation,
  lang,
}: {
  interventions: InterventionRecord[];
  impacts: Record<string, ImpactAnalysis>;
  clusters: RootCauseCluster[];
  evaluation?: EvaluationSummary;
  lang: Lang;
}) {
  const sorted = [...interventions].sort(
    (a, b) => Number(b.after_repeat_rate != null) - Number(a.after_repeat_rate != null),
  );
  const [selectedId, setSelectedId] = useState<string>(sorted[0]?.id ?? "");
  const activeIv = sorted.find((x) => x.id === selectedId) ?? sorted[0];
  const imp = activeIv ? impacts[activeIv.id] : undefined;

  const selectedDropPct =
    imp && imp.treated_after_rate != null && imp.treated_before_rate > 0
      ? Math.round(((imp.treated_before_rate - imp.treated_after_rate) / imp.treated_before_rate) * 100)
      : null;

  const overallDropPct =
    evaluation && evaluation.before_repeat_rate > 0
      ? ((evaluation.before_repeat_rate - evaluation.after_repeat_rate) / evaluation.before_repeat_rate) *
        100
      : null;

  return (
    <section aria-label="Before and after impact evaluation">
      {(selectedDropPct !== null || overallDropPct !== null) && (
        <div
          className="card"
          style={{
            borderLeft: "4px solid #34d399",
            background: "linear-gradient(135deg, #0b1623 0%, #132536 100%)",
          }}
        >
          <div className="muted-text">
            {lang === "hi"
              ? "सिंथेटिक मूल्यांकन मुख्य परिणाम"
              : "Headline Impact (Simulated Synthetic Evaluation)"}
          </div>
          <div style={{ fontSize: "1.65rem", fontWeight: 800, color: "#6ee7b7", margin: "0.2rem 0" }}>
            {selectedDropPct !== null && imp
              ? lang === "hi"
                ? `दोहराई जाने वाली शिकायतें ${selectedDropPct}% कम (${imp.treated_block})`
                : `Repeat complaints ${selectedDropPct}% lower in ${imp.treated_block}`
              : lang === "hi"
                ? `दोहराई जाने वाली शिकायतें ${overallDropPct?.toFixed(1)}% कम`
                : `Repeat complaints ${overallDropPct?.toFixed(1)}% lower`}
          </div>
          {evaluation && overallDropPct !== null && (
            <div className="muted-text">
              Overall simulated cohort: {(evaluation.before_repeat_rate * 100).toFixed(1)}% &rarr;{" "}
              {(evaluation.after_repeat_rate * 100).toFixed(1)}% (-{overallDropPct.toFixed(1)}% relative
              reduction across closed interventions)
            </div>
          )}
        </div>
      )}

      {activeIv && imp && (
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Before / After &amp; Control Wards (Difference-in-Differences)</h2>
          <label htmlFor="imp-iv-select" className="field-label">Select Intervention</label>
          <select
            id="imp-iv-select"
            className="input-control"
            value={activeIv.id}
            onChange={(e) => setSelectedId(e.target.value)}
          >
            {sorted.map((iv) => (
              <option key={iv.id} value={iv.id}>
                {iv.id} — {iv.district} / {iv.block_ward} ({iv.department}) [{iv.action_status}]
              </option>
            ))}
          </select>

          <div className="kpi-grid" style={{ marginTop: "0.9rem" }}>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Treated Pre-Action Repeat</div>
              <div className="kpi-val">{(imp.treated_before_rate * 100).toFixed(1)}%</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Treated Post-Action Repeat</div>
              <div className="kpi-val">
                {imp.treated_after_rate != null ? `${(imp.treated_after_rate * 100).toFixed(1)}%` : "Pending"}
              </div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Control Wards Repeat</div>
              <div className="kpi-val">{(imp.control_after_rate * 100).toFixed(1)}%</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">DiD Net Effect</div>
              <div className="kpi-val">{imp.did_effect_pp != null ? `${imp.did_effect_pp} pp` : "Pending"}</div>
            </div>
          </div>

          <p className="muted-text" style={{ margin: "0.75rem 0" }}>
            <strong>Matched Control Wards:</strong> {imp.control_blocks.join(", ") || "None"}
          </p>
          <div className="card" style={{ background: "#0b0f19", marginBottom: "0.85rem" }}>
            <strong>Confidence Note:</strong> {imp.confidence_note}
          </div>

          <ImpactLineChart series={imp.weekly_series} />
        </div>
      )}

      <WhatIfPanel clusters={clusters} lang={lang} />
    </section>
  );
}
