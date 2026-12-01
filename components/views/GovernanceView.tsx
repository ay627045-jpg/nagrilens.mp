"use client";

import type { AuditLogEntry, GovernanceStats } from "@/lib/types";

export function GovernanceView({
  stats,
  auditLogs,
}: {
  stats: GovernanceStats;
  auditLogs: AuditLogEntry[];
}) {
  const p = stats.pii_redacted_totals;

  return (
    <section aria-label="Privacy governance and shadow-mode audit log">
      <div className="card" style={{ borderLeft: "4px solid #34d399" }}>
        <h2 style={{ marginTop: 0 }}>Shadow-Mode &amp; Non-Punitive Charter</h2>
        <p style={{ marginBottom: 0 }}>
          System only recommends and logs — zero automated ticket closures or adverse action against citizens or officers.
          All free-text grievances pass regex/contextual PII scrubbing before NLP processing, and locations are strictly
          aggregated to block/ward level.
        </p>
      </div>

      <div className="kpi-grid">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Phones Redacted</div>
          <div className="kpi-val">{(p.phone ?? 0).toLocaleString()}</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Aadhaar-Like Redacted</div>
          <div className="kpi-val">{(p.aadhaar ?? 0).toLocaleString()}</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Names Redacted</div>
          <div className="kpi-val">{(p.name ?? 0).toLocaleString()}</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Addresses Redacted</div>
          <div className="kpi-val">{(p.address ?? 0).toLocaleString()}</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Emails / Samagra IDs</div>
          <div className="kpi-val">{((p.email ?? 0) + (p.id ?? 0)).toLocaleString()}</div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Immutable Model &amp; Officer Audit Trail ({auditLogs.length} entries)</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Timestamp</th>
                <th scope="col">Event</th>
                <th scope="col">Entity</th>
                <th scope="col">Model</th>
                <th scope="col">Inputs Hash</th>
                <th scope="col">Confidence</th>
                <th scope="col">Human Review</th>
                <th scope="col">Decision</th>
                <th scope="col">Shadow</th>
              </tr>
            </thead>
            <tbody>
              {auditLogs.slice(0, 80).map((lg) => (
                <tr key={lg.id}>
                  <td>{lg.timestamp.slice(0, 19)}</td>
                  <td>{lg.event_type}</td>
                  <td>{lg.entity_id}</td>
                  <td>{lg.model_version}</td>
                  <td><code>{lg.inputs_hash.slice(0, 12)}…</code></td>
                  <td>{lg.confidence_score != null ? lg.confidence_score.toFixed(2) : "—"}</td>
                  <td>{String(lg.human_review_required)}</td>
                  <td>{lg.officer_decision ?? "pending"}</td>
                  <td>{String(lg.shadow_mode)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
