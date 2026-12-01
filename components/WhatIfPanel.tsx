"use client";

import { useState } from "react";
import { rcLabel } from "@/lib/i18n";
import type { Lang, RootCauseCluster } from "@/lib/types";
import { estimateWhatIfImpact } from "@/lib/whatIf";

export function WhatIfPanel({ clusters, lang }: { clusters: RootCauseCluster[]; lang: Lang }) {
  const [selectedId, setSelectedId] = useState<string>(clusters[0]?.id ?? "");
  const [coverage, setCoverage] = useState<number>(80);

  if (!clusters.length) return null;
  const active = clusters.find((c) => c.id === selectedId) ?? clusters[0];
  const est = estimateWhatIfImpact(active, coverage);

  return (
    <section className="card" aria-label="What-if preventive impact simulator">
      <h3 style={{ marginTop: 0 }}>
        {lang === "hi" ? "संभावित प्रभाव अनुमान (What-If Simulator)" : "What-If Preventive Impact Simulator"}
      </h3>
      <p className="pill pill-synth" style={{ marginBottom: "0.8rem" }}>
        {lang === "hi"
          ? "केवल अनुमान: यह ऐतिहासिक/सिंथेटिक प्लेबुक रेंज पर आधारित अनुमान है"
          : "ESTIMATE ONLY: Heuristic range based on synthetic root-cause playbooks"}
      </p>

      <div className="controls-grid">
        <div>
          <label htmlFor="whatif-cluster" className="field-label">
            Target Root-Cause Cluster
          </label>
          <select
            id="whatif-cluster"
            className="input-control"
            value={active.id}
            onChange={(e) => setSelectedId(e.target.value)}
          >
            {clusters.slice(0, 40).map((c) => (
              <option key={c.id} value={c.id}>
                {c.id} — {c.district} / {c.block_ward} ({rcLabel(c.root_cause_type, lang)})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="whatif-coverage" className="field-label">
            Field Execution Coverage: {coverage}%
          </label>
          <input
            id="whatif-coverage"
            type="range"
            min={40}
            max={100}
            step={5}
            value={coverage}
            onChange={(e) => setCoverage(Number(e.target.value))}
          />
        </div>
      </div>

      <div className="kpi-grid" style={{ marginBottom: 0 }}>
        <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
          <div className="muted-text">Current Cluster Repeats</div>
          <div className="kpi-val">
            {est.currentRepeats} / {active.grievance_count}
          </div>
        </div>
        <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
          <div className="muted-text">Estimated Repeats Prevented</div>
          <div className="kpi-val">
            {est.preventedLow} – {est.preventedHigh}
          </div>
        </div>
        <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
          <div className="muted-text">Estimated Post-Action Repeat Rate</div>
          <div className="kpi-val">
            {(est.postRateLow * 100).toFixed(1)}% – {(est.postRateHigh * 100).toFixed(1)}%
          </div>
        </div>
      </div>
    </section>
  );
}
