"use client";

import { useState } from "react";
import { rcLabel, STRINGS } from "@/lib/i18n";
import type { InterventionRecord, Lang } from "@/lib/types";

interface InterventionsViewProps {
  interventions: InterventionRecord[];
  lang: Lang;
  onSaveDecision: (
    base: InterventionRecord,
    payload: {
      officer_decision: "accepted" | "rejected" | "edited";
      action_owner: string;
      due_date: string | null;
      action_status: "pending" | "in_progress" | "closed";
      edited_action: string | null;
      action_taken: string | null;
      after_repeat_rate: number | null;
      officer_notes: string | null;
    },
  ) => void;
  onResetDemo: () => void;
}

export function InterventionsView({
  interventions,
  lang,
  onSaveDecision,
  onResetDemo,
}: InterventionsViewProps) {
  const [selectedId, setSelectedId] = useState<string>(interventions[0]?.id ?? "");
  const active = interventions.find((x) => x.id === selectedId) ?? interventions[0];

  const [decision, setDecision] = useState<"accepted" | "rejected" | "edited">(
    active?.officer_decision === "rejected" || active?.officer_decision === "edited"
      ? active.officer_decision
      : "accepted",
  );
  const [owner, setOwner] = useState<string>(
    active?.action_owner ?? (active ? `${active.department} Block Nodal Officer` : ""),
  );
  const [dueDate, setDueDate] = useState<string>(
    active?.due_date ? active.due_date.slice(0, 10) : "2026-12-15",
  );
  const [status, setStatus] = useState<"pending" | "in_progress" | "closed">(
    active?.action_status ?? "in_progress",
  );
  const [editedAction, setEditedAction] = useState<string>(active?.edited_action ?? "");
  const [actionTaken, setActionTaken] = useState<string>(active?.action_taken ?? "");
  const [afterRate, setAfterRate] = useState<string>(
    active?.after_repeat_rate != null
      ? String(active.after_repeat_rate)
      : active
        ? (active.before_repeat_rate * 0.42).toFixed(2)
        : "0.15",
  );
  const [notes, setNotes] = useState<string>("");
  const [statusMsg, setStatusMsg] = useState<string>("");

  function handleSelectChange(newId: string) {
    setSelectedId(newId);
    const next = interventions.find((x) => x.id === newId);
    if (!next) return;
    setDecision(next.officer_decision === "pending" ? "accepted" : next.officer_decision);
    setOwner(next.action_owner ?? `${next.department} Block Nodal Officer`);
    setDueDate(next.due_date ? next.due_date.slice(0, 10) : "2026-12-15");
    setStatus(next.action_status);
    setEditedAction(next.edited_action ?? "");
    setActionTaken(next.action_taken ?? "");
    setAfterRate(
      next.after_repeat_rate != null
        ? String(next.after_repeat_rate)
        : (next.before_repeat_rate * 0.42).toFixed(2),
    );
    setStatusMsg("");
  }

  if (!active) return <div className="card">{STRINGS[lang].noData}</div>;

  const acceptedCount = interventions.filter(
    (x) => x.officer_decision === "accepted" || x.officer_decision === "edited",
  ).length;
  const closedCount = interventions.filter((x) => x.action_status === "closed").length;

  return (
    <section aria-label="Officer interventions workflow">
      <div className="kpi-grid">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Total Recommendations</div>
          <div className="kpi-val">{interventions.length}</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Accepted / Edited</div>
          <div className="kpi-val">{acceptedCount}</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Actions Closed</div>
          <div className="kpi-val">{closedCount}</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">Action Closure Rate</div>
          <div className="kpi-val">
            {acceptedCount ? `${Math.round((closedCount / acceptedCount) * 100)}%` : "0%"}
          </div>
        </div>
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
          <label htmlFor="iv-select" className="field-label">
            Select Preventive Recommendation (Persisted in Browser localStorage Demo Mode)
          </label>
          <button type="button" className="btn" onClick={onResetDemo}>
            Reset Demo Edits
          </button>
        </div>
        <select
          id="iv-select"
          className="input-control"
          value={active.id}
          onChange={(e) => handleSelectChange(e.target.value)}
        >
          {interventions.map((iv) => (
            <option key={iv.id} value={iv.id}>
              {iv.id} — {iv.district} / {iv.block_ward} [{iv.officer_decision} / {iv.action_status}]
            </option>
          ))}
        </select>

        <div className="card" style={{ marginTop: "0.85rem", background: "#0b0f19" }}>
          <div className="btn-row" style={{ marginBottom: "0.5rem" }}>
            <span className="pill pill-review">🧑‍⚖️ {STRINGS[lang].humanReview}</span>
            <span className="pill pill-shadow">Confidence: {active.confidence_score.toFixed(2)}</span>
            <span className="pill pill-synth">{rcLabel(active.root_cause_type, lang)}</span>
          </div>
          <p style={{ margin: "0.3rem 0" }}>
            <strong>Recommended Action:</strong> {active.recommended_action}
          </p>
          <p className="muted-text" style={{ margin: 0 }}>
            <strong>Why Recommended:</strong> {active.explanation}
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSaveDecision(active, {
              officer_decision: decision,
              action_owner: owner,
              due_date: dueDate ? `${dueDate}T00:00:00Z` : null,
              action_status: status,
              edited_action: decision === "edited" ? editedAction : null,
              action_taken: actionTaken || null,
              after_repeat_rate: status === "closed" ? Number.parseFloat(afterRate) || 0 : null,
              officer_notes: notes || null,
            });
            setStatusMsg(`Saved '${decision}' (${status}) to demo localStorage audit log.`);
          }}
        >
          <div className="controls-grid">
            <div>
              <label htmlFor="iv-dec" className="field-label">Officer Decision</label>
              <select
                id="iv-dec"
                className="input-control"
                value={decision}
                onChange={(e) => setDecision(e.target.value as "accepted" | "rejected" | "edited")}
              >
                <option value="accepted">Accept</option>
                <option value="edited">Edit</option>
                <option value="rejected">Reject</option>
              </select>
            </div>
            <div>
              <label htmlFor="iv-owner" className="field-label">Action Owner (Designation Only)</label>
              <input
                id="iv-owner"
                className="input-control"
                value={owner}
                onChange={(e) => setOwner(e.target.value)}
              />
            </div>
            <div>
              <label htmlFor="iv-due" className="field-label">Target Due Date</label>
              <input
                id="iv-due"
                type="date"
                className="input-control"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
              />
            </div>
            <div>
              <label htmlFor="iv-stat" className="field-label">Action Status</label>
              <select
                id="iv-stat"
                className="input-control"
                value={status}
                onChange={(e) => setStatus(e.target.value as "pending" | "in_progress" | "closed")}
              >
                <option value="pending">pending</option>
                <option value="in_progress">in_progress</option>
                <option value="closed">closed</option>
              </select>
            </div>
          </div>

          {decision === "edited" && (
            <div style={{ marginBottom: "0.75rem" }}>
              <label htmlFor="iv-edited" className="field-label">Edited Action Plan</label>
              <textarea
                id="iv-edited"
                rows={2}
                required
                className="input-control"
                value={editedAction}
                onChange={(e) => setEditedAction(e.target.value)}
              />
            </div>
          )}

          <div className="controls-grid">
            <div>
              <label htmlFor="iv-taken" className="field-label">Field Action Taken</label>
              <input
                id="iv-taken"
                className="input-control"
                value={actionTaken}
                onChange={(e) => setActionTaken(e.target.value)}
                placeholder="e.g. Dispatched mobile repair unit"
              />
            </div>
            <div>
              <label htmlFor="iv-rate" className="field-label">Observed Post-Action Repeat Rate (0–1)</label>
              <input
                id="iv-rate"
                type="number"
                step="0.01"
                min="0"
                max="1"
                className="input-control"
                value={afterRate}
                onChange={(e) => setAfterRate(e.target.value)}
              />
            </div>
            <div>
              <label htmlFor="iv-notes" className="field-label">Audit Remarks</label>
              <input
                id="iv-notes"
                className="input-control"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>
          </div>

          <div className="btn-row" style={{ alignItems: "center" }}>
            <button type="submit" className="btn btn-primary">
              Save Decision (Logs to Audit Trail)
            </button>
            <span aria-live="polite" className="muted-text">
              {statusMsg}
            </span>
          </div>
        </form>
      </div>
    </section>
  );
}
