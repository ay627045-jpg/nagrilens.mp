import type { AuditLogEntry, InterventionRecord } from "./types";

const STORAGE_IV_KEY = "nagrilens_demo_interventions_v1";
const STORAGE_AUDIT_KEY = "nagrilens_demo_audit_v1";

export interface DemoOverrideState {
  interventions: Record<string, Partial<InterventionRecord>>;
  auditLogs: AuditLogEntry[];
}

export function loadDemoState(storage?: Storage): DemoOverrideState {
  const store = storage ?? (typeof window !== "undefined" ? window.localStorage : undefined);
  if (!store) {
    return { interventions: {}, auditLogs: [] };
  }
  try {
    const rawIv = store.getItem(STORAGE_IV_KEY);
    const rawAu = store.getItem(STORAGE_AUDIT_KEY);
    return {
      interventions: rawIv ? (JSON.parse(rawIv) as Record<string, Partial<InterventionRecord>>) : {},
      auditLogs: rawAu ? (JSON.parse(rawAu) as AuditLogEntry[]) : [],
    };
  } catch {
    return { interventions: {}, auditLogs: [] };
  }
}

export function saveOfficerDecision(
  baseIntervention: InterventionRecord,
  update: {
    officer_decision: "accepted" | "rejected" | "edited";
    action_owner: string;
    due_date: string | null;
    action_status: "pending" | "in_progress" | "closed";
    edited_action: string | null;
    action_taken: string | null;
    after_repeat_rate: number | null;
    officer_notes: string | null;
    model_version: string;
  },
  storage?: Storage,
): DemoOverrideState {
  const current = loadDemoState(storage);
  const nowIso = new Date().toISOString();

  const updatedPatch: Partial<InterventionRecord> = {
    officer_decision: update.officer_decision,
    action_owner: update.action_owner,
    due_date: update.due_date,
    action_status: update.action_status,
    edited_action: update.edited_action,
    action_taken: update.action_taken,
    after_repeat_rate: update.after_repeat_rate,
    updated_at: nowIso,
  };

  const nextInterventions = {
    ...current.interventions,
    [baseIntervention.id]: updatedPatch,
  };

  const auditEntry: AuditLogEntry = {
    id: Date.now(),
    timestamp: nowIso,
    event_type: "officer_decision",
    entity_id: baseIntervention.id,
    model_version: update.model_version,
    inputs_hash: `local-${baseIntervention.id}-${update.officer_decision}`,
    confidence_score: baseIntervention.confidence_score,
    human_review_required: true,
    officer_decision: update.officer_decision,
    officer_notes: update.officer_notes,
    shadow_mode: true,
  };

  const nextAudit = [auditEntry, ...current.auditLogs].slice(0, 100);
  const store = storage ?? (typeof window !== "undefined" ? window.localStorage : undefined);
  if (store) {
    store.setItem(STORAGE_IV_KEY, JSON.stringify(nextInterventions));
    store.setItem(STORAGE_AUDIT_KEY, JSON.stringify(nextAudit));
  }

  return { interventions: nextInterventions, auditLogs: nextAudit };
}

export function clearDemoState(storage?: Storage): void {
  const store = storage ?? (typeof window !== "undefined" ? window.localStorage : undefined);
  if (!store) return;
  store.removeItem(STORAGE_IV_KEY);
  store.removeItem(STORAGE_AUDIT_KEY);
}
