"use client";

import { useState } from "react";
import type { IssueThread, ResolutionQualityWindow } from "@/lib/types";

export function QualityView({
  windows,
  threads,
}: {
  windows: Record<"7" | "14" | "30", ResolutionQualityWindow>;
  threads: IssueThread[];
}) {
  const [nDays, setNDays] = useState<"7" | "14" | "30">("14");
  const rq = windows[nDays];

  const rankedDepts = [...rq.by_department].sort(
    (a, b) =>
      b.reopen_rate + b.sla_breach_rate + b.closed_repeated_within_n_days_rate -
      (a.reopen_rate + a.sla_breach_rate + a.closed_repeated_within_n_days_rate),
  );

  return (
    <section aria-label="Resolution quality and issue threads">
      <div className="card">
        <span className="field-label" id="rq-win-lbl">
          Closed-but-Repeated Window (N Days)
        </span>
        <div className="btn-row" role="group" aria-labelledby="rq-win-lbl">
          {(["7", "14", "30"] as const).map((w) => (
            <button
              key={w}
              type="button"
              className={`btn ${nDays === w ? "btn-primary" : ""}`}
              aria-pressed={nDays === w}
              onClick={() => setNDays(w)}
            >
              {w} Days
            </button>
          ))}
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Department Closure Quality</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Department</th>
                  <th scope="col">Median Close</th>
                  <th scope="col">SLA</th>
                  <th scope="col">Reopen</th>
                  <th scope="col">Closed&rarr;Repeat ({nDays}d)</th>
                </tr>
              </thead>
              <tbody>
                {rankedDepts.map((d) => (
                  <tr key={d.group_key}>
                    <td>{d.group_key}</td>
                    <td>{d.median_close_days}d</td>
                    <td>{d.sla_target_days}d</td>
                    <td>{(d.reopen_rate * 100).toFixed(1)}%</td>
                    <td><strong>{(d.closed_repeated_within_n_days_rate * 100).toFixed(1)}%</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Top Blocks: Closed &rarr; Repeated Within {nDays} Days</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">District :: Block</th>
                  <th scope="col">Closed&rarr;Repeat</th>
                  <th scope="col">Reopen</th>
                  <th scope="col">SLA Breach</th>
                </tr>
              </thead>
              <tbody>
                {rq.top_hotspot_locations.map((loc) => (
                  <tr key={loc.group_key}>
                    <td>{loc.group_key}</td>
                    <td><strong>{(loc.closed_repeated_within_n_days_rate * 100).toFixed(1)}%</strong></td>
                    <td>{(loc.reopen_rate * 100).toFixed(1)}%</td>
                    <td>{(loc.sla_breach_rate * 100).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Top Linked Near-Duplicate Issue Threads</h3>
        <div className="table-wrap" style={{ maxHeight: "300px" }}>
          <table>
            <thead>
              <tr>
                <th scope="col">Thread ID</th>
                <th scope="col">Location</th>
                <th scope="col">Department</th>
                <th scope="col">Count</th>
                <th scope="col">Repeats</th>
                <th scope="col">Representative Redacted Text</th>
              </tr>
            </thead>
            <tbody>
              {threads.map((th) => (
                <tr key={th.id}>
                  <td>{th.id}</td>
                  <td>{th.district} / {th.block_ward}</td>
                  <td>{th.department}</td>
                  <td>{th.grievance_count}</td>
                  <td>{th.repeat_count}</td>
                  <td>{th.representative_text}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
