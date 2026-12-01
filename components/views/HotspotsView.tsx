"use client";

import { useMemo, useState } from "react";
import { PriorityBadge } from "@/components/GuardrailBanner";
import type { HotspotRow } from "@/lib/types";

export function HotspotsView({ rows }: { rows: HotspotRow[] }) {
  const [dist, setDist] = useState("All");
  const [dept, setDept] = useState("All");
  const [cat, setCat] = useState("All");
  const [tier, setTier] = useState("All");
  const [maxRecencyDays, setMaxRecencyDays] = useState<number>(180);

  const dists = useMemo(() => ["All", ...Array.from(new Set(rows.map((r) => r.district))).sort()], [rows]);
  const depts = useMemo(() => ["All", ...Array.from(new Set(rows.map((r) => r.department))).sort()], [rows]);
  const cats = useMemo(() => ["All", ...Array.from(new Set(rows.map((r) => r.category))).sort()], [rows]);

  const filtered = useMemo(
    () =>
      rows.filter(
        (r) =>
          (dist === "All" || r.district === dist) &&
          (dept === "All" || r.department === dept) &&
          (cat === "All" || r.category === cat) &&
          (tier === "All" || r.priority_tier === tier) &&
          r.recency_days <= maxRecencyDays,
      ),
    [rows, dist, dept, cat, tier, maxRecencyDays],
  );

  function downloadCsv() {
    const header =
      "priority_tier,priority_score,district,block_ward,department,category,grievance_count,repeat_rate,reopen_rate,sla_breach_rate\n";
    const body = filtered
      .map(
        (r) =>
          `${r.priority_tier},${r.priority_score},"${r.district}","${r.block_ward}","${r.department}","${r.category}",${r.grievance_count},${r.repeat_rate},${r.reopen_rate},${r.sla_breach_rate}`,
      )
      .join("\n");
    const blob = new Blob([header + body], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "nagrilens_hotspots.csv";
    a.click();
  }

  return (
    <section className="card" aria-label="Hotspots and priority scoring">
      <h2 style={{ marginTop: 0 }}>Hotspots &amp; Priority Triage</h2>
      <p className="muted-text">
        Priority Score = repeat_rate &times; normalized_volume &times; severity_weight &times; recency_weight (0–100).
      </p>

      <div className="controls-grid">
        <div>
          <label htmlFor="hs-dist" className="field-label">District</label>
          <select id="hs-dist" className="input-control" value={dist} onChange={(e) => setDist(e.target.value)}>
            {dists.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="hs-dept" className="field-label">Department</label>
          <select id="hs-dept" className="input-control" value={dept} onChange={(e) => setDept(e.target.value)}>
            {depts.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="hs-cat" className="field-label">Category</label>
          <select id="hs-cat" className="input-control" value={cat} onChange={(e) => setCat(e.target.value)}>
            {cats.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="hs-tier" className="field-label">Priority Tier</label>
          <select id="hs-tier" className="input-control" value={tier} onChange={(e) => setTier(e.target.value)}>
            <option value="All">All</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        </div>
        <div>
          <label htmlFor="hs-recency" className="field-label">Active Window</label>
          <select
            id="hs-recency"
            className="input-control"
            value={maxRecencyDays}
            onChange={(e) => setMaxRecencyDays(Number(e.target.value))}
          >
            <option value={180}>All (180 days)</option>
            <option value={30}>Last 30 days</option>
            <option value={14}>Last 14 days</option>
            <option value={7}>Last 7 days</option>
          </select>
        </div>
        <div style={{ display: "flex", alignItems: "flex-end" }}>
          <button type="button" className="btn btn-primary" onClick={downloadCsv}>
            Export CSV ({filtered.length})
          </button>
        </div>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Tier</th>
              <th scope="col">Score</th>
              <th scope="col">District</th>
              <th scope="col">Block / Ward</th>
              <th scope="col">Department</th>
              <th scope="col">Category</th>
              <th scope="col">Count</th>
              <th scope="col">Repeat</th>
              <th scope="col">Reopen</th>
              <th scope="col">SLA Breach</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <tr key={`${r.district}-${r.block_ward}-${r.department}-${r.category}`}>
                <td><PriorityBadge tier={r.priority_tier} /></td>
                <td><strong>{r.priority_score}</strong></td>
                <td>{r.district}</td>
                <td>{r.block_ward}</td>
                <td>{r.department}</td>
                <td>{r.category}</td>
                <td>{r.grievance_count}</td>
                <td>{(r.repeat_rate * 100).toFixed(1)}%</td>
                <td>{(r.reopen_rate * 100).toFixed(1)}%</td>
                <td>{(r.sla_breach_rate * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
