"use client";

import type { AuditLogEntry, EvaluationSummary, GovernanceStats, Lang, OverviewMetrics } from "@/lib/types";

export function GovernanceView({
  stats,
  auditLogs,
  overview,
  evaluation,
  lang,
}: {
  stats: GovernanceStats;
  auditLogs: AuditLogEntry[];
  overview: OverviewMetrics;
  evaluation?: EvaluationSummary;
  lang: Lang;
}) {
  const p = stats.pii_redacted_totals;
  const repeatDropPct = evaluation
    ? Math.round(
        ((evaluation.before_repeat_rate - evaluation.after_repeat_rate) /
          Math.max(0.0001, evaluation.before_repeat_rate)) *
          100,
      )
    : null;

  return (
    <section aria-label="Privacy governance, benchmark scorecard, and shadow-mode audit log">
      <div className="card" style={{ borderLeft: "4px solid #34d399" }}>
        <h2 style={{ marginTop: 0 }}>
          {lang === "hi"
            ? "शैडो-मोड एवं गैर-दंडात्मक चार्टर"
            : "Shadow-Mode & Non-Punitive Charter"}
        </h2>
        <p style={{ marginBottom: 0 }}>
          {lang === "hi"
            ? "सिस्टम केवल सुझाव देता है और ऑडिट लॉग रखता है — नागरिकों या अधिकारियों के विरुद्ध कोई स्वचालित कार्रवाई नहीं। सभी शिकायतें प्रोसेसिंग से पहले PII-संपादित (redacted) होती हैं।"
            : "System only recommends and logs — zero automated ticket closures or adverse action against citizens or officers. All free-text grievances pass regex/contextual PII scrubbing before NLP processing, and locations are strictly aggregated to block/ward level."}
        </p>
      </div>

      {evaluation && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>
            {lang === "hi"
              ? "मूल्यांकन एवं 6-मानदंड प्रमाण (सिंथेटिक बेंचमार्क)"
              : "Reproducible Evaluation & 6-Criteria Proof (Synthetic Benchmark)"}
          </h3>
          <div className="kpi-grid" style={{ marginBottom: "0.5rem" }}>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Planted Root-Cause Recall</div>
              <div className="kpi-val">{(evaluation.planted_recall * 100).toFixed(0)}% (6/6)</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Root-Cause Taxonomy Acc.</div>
              <div className="kpi-val">{(evaluation.root_cause_accuracy * 100).toFixed(1)}%</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Classifier Macro F1</div>
              <div className="kpi-val">{evaluation.sub_category_macro_f1.toFixed(3)}</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Mean Time-to-Detect</div>
              <div className="kpi-val">{evaluation.mean_time_to_detect_days ?? "—"} d</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Simulated Repeat Drop</div>
              <div className="kpi-val">
                {(evaluation.before_repeat_rate * 100).toFixed(1)}% &rarr;{" "}
                {(evaluation.after_repeat_rate * 100).toFixed(1)}%
              </div>
              <div className="kpi-delta">-{repeatDropPct}% relative drop</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">Simulated Officer Accept / Close</div>
              <div className="kpi-val">
                {(evaluation.simulated_acceptance_rate * 100).toFixed(0)}% /{" "}
                {(evaluation.simulated_closure_rate * 100).toFixed(0)}%
              </div>
            </div>
          </div>
          <p className="muted-text" style={{ marginBottom: 0 }}>
            Reproduced directly from <code>scripts/evaluate.py</code> over {overview.total_grievances.toLocaleString()}{" "}
            synthetic grievances (<code>METRICS.md</code>). Security headers: HSTS, CSP, X-Frame-Options: DENY,
            nosniff.
          </p>
        </div>
      )}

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
        <h3 style={{ marginTop: 0 }}>
          {lang === "hi"
            ? `अपरिवर्तनीय मॉडल एवं अधिकारी ऑडिट लॉग (${auditLogs.length})`
            : `Immutable Model & Officer Audit Trail (${auditLogs.length} entries)`}
        </h3>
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
