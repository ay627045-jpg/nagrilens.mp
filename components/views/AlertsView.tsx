"use client";

import { useState } from "react";
import { PriorityBadge } from "@/components/GuardrailBanner";
import type { EmergingAlert, ForecastRow } from "@/lib/types";

export function AlertsView({
  alerts,
  forecast,
}: {
  alerts: EmergingAlert[];
  forecast: ForecastRow[];
}) {
  const [sev, setSev] = useState<string>("All");
  const filteredAlerts = alerts.filter((a) => sev === "All" || a.severity === sev);

  return (
    <section aria-label="Emerging alerts and early warning forecast">
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.6rem" }}>
          <h2 style={{ margin: 0 }}>1. Emerging-Issue Alerts &amp; Time-to-Detect</h2>
          <div style={{ minWidth: "180px" }}>
            <label htmlFor="al-sev" className="field-label">Severity Filter</label>
            <select id="al-sev" className="input-control" value={sev} onChange={(e) => setSev(e.target.value)}>
              <option value="All">All</option>
              <option value="critical">critical</option>
              <option value="high">high</option>
              <option value="medium">medium</option>
            </select>
          </div>
        </div>

        <div className="table-wrap" style={{ marginTop: "0.75rem", maxHeight: "300px" }}>
          <table>
            <thead>
              <tr>
                <th scope="col">Severity</th>
                <th scope="col">Department</th>
                <th scope="col">District / Block</th>
                <th scope="col">Onset Date</th>
                <th scope="col">Detected Date</th>
                <th scope="col">Time-to-Detect</th>
                <th scope="col">Baseline &rarr; Observed</th>
                <th scope="col">Z-Score</th>
              </tr>
            </thead>
            <tbody>
              {filteredAlerts.map((a) => (
                <tr key={a.id}>
                  <td><PriorityBadge tier={a.severity === "critical" ? "High" : "Medium"} /></td>
                  <td>{a.department}</td>
                  <td>{a.district} / {a.block_ward}</td>
                  <td>{(a.pattern_start_date || "").slice(0, 10) || "—"}</td>
                  <td>{a.alert_date.slice(0, 10)}</td>
                  <td><strong>{a.time_to_detect_days ?? "—"} d</strong></td>
                  <td>{a.baseline_count} &rarr; <strong>{a.observed_count}</strong></td>
                  <td>{a.z_score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>2. Early-Warning Forecast (Next 2–4 Weeks Expected Repeat Risk)</h2>
        <p className="muted-text">
          Statistical projection combining 14-day momentum against rolling 28-day baseline (estimate).
        </p>
        <div className="table-wrap" style={{ maxHeight: "300px" }}>
          <table>
            <thead>
              <tr>
                <th scope="col">Risk</th>
                <th scope="col">District / Block</th>
                <th scope="col">Department</th>
                <th scope="col">Recent 14d</th>
                <th scope="col">Baseline 14d</th>
                <th scope="col">Expected Repeats (4w)</th>
                <th scope="col">Trend</th>
              </tr>
            </thead>
            <tbody>
              {forecast.map((f) => (
                <tr key={`${f.district}-${f.block_ward}-${f.department}`}>
                  <td><PriorityBadge tier={f.risk_tier} /></td>
                  <td>{f.district} / {f.block_ward}</td>
                  <td>{f.department}</td>
                  <td>{f.recent_14d_count}</td>
                  <td>{f.baseline_14d_count}</td>
                  <td><strong>{f.predicted_repeat_complaints_next_4w}</strong></td>
                  <td>{f.trend_direction}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
