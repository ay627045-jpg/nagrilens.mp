import { describe, expect, it } from "vitest";
import { GET as healthGet } from "@/app/api/health/route";
import { formatClusterSummary, rcLabel, STRINGS } from "@/lib/i18n";
import { parseNlQuery } from "@/lib/searchParser";
import { clearDemoState, loadDemoState, saveOfficerDecision } from "@/lib/storage";
import { estimateWhatIfImpact } from "@/lib/whatIf";
import type { InterventionRecord, RootCauseCluster } from "@/lib/types";

class MemoryStorage implements Storage {
  private map = new Map<string, string>();
  get length(): number {
    return this.map.size;
  }
  clear(): void {
    this.map.clear();
  }
  getItem(key: string): string | null {
    return this.map.get(key) ?? null;
  }
  key(index: number): string | null {
    return Array.from(this.map.keys())[index] ?? null;
  }
  removeItem(key: string): void {
    this.map.delete(key);
  }
  setItem(key: string, value: string): void {
    this.map.set(key, value);
  }
}

describe("searchParser", () => {
  it("parses district, department, metric, and window from NL query", () => {
    const parsed = parseNlQuery("Indore water supply repeat complaints last 30 days", [
      "Bhopal",
      "Indore",
    ]);
    expect(parsed.district).toBe("Indore");
    expect(parsed.department).toBe("PHED");
    expect(parsed.category).toBe("Drinking Water Supply");
    expect(parsed.metricFocus).toBe("repeat_rate");
    expect(parsed.daysWindow).toBe(30);
  });
});

describe("i18n", () => {
  it("renders English and Hindi root-cause summaries", () => {
    const cl: RootCauseCluster = {
      id: "CLU-00001",
      department: "PHED",
      district: "Bhopal",
      block_ward: "Berasia Block",
      category: "Drinking Water Supply",
      root_cause_type: "infrastructure_fault",
      root_cause_confidence: 0.9,
      root_cause_reasoning: "Handpump failure",
      top_terms: ["handpump", "cylinder"],
      example_redacted_texts: ["Broken handpump"],
      grievance_count: 50,
      repeat_rate: 0.72,
      reopen_rate: 0.4,
      sla_breach_rate: 0.25,
      closed_repeat_n_days_rate: 0.3,
      trend_slope: 1.2,
      window_start: null,
      window_end: null,
    };
    expect(STRINGS.hi.appTitle).toContain("नागरीलेंस");
    expect(rcLabel("infrastructure_fault", "hi")).toContain("बुनियादी");
    expect(formatClusterSummary(cl, "en")).toContain("Berasia Block");
    expect(formatClusterSummary(cl, "hi")).toContain("Bhopal");
  });
});

describe("storage", () => {
  it("persists officer decisions and audit trail in Storage", () => {
    const store = new MemoryStorage();
    const iv: InterventionRecord = {
      id: "INT-00001",
      cluster_id: "CLU-00001",
      alert_id: null,
      department: "PHED",
      district: "Bhopal",
      block_ward: "Berasia Block",
      root_cause_type: "infrastructure_fault",
      recommended_action: "Dispatch mobile repair unit",
      explanation: "High repeat rate",
      confidence_score: 0.91,
      human_review_required: true,
      source: "rule+retrieval",
      officer_decision: "pending",
      edited_action: null,
      action_taken: null,
      action_status: "pending",
      action_owner: null,
      due_date: null,
      before_repeat_rate: 0.78,
      after_repeat_rate: null,
      updated_at: "2026-12-01T00:00:00Z",
    };

    const next = saveOfficerDecision(
      iv,
      {
        officer_decision: "accepted",
        action_owner: "PHED Block Nodal Officer",
        due_date: "2026-12-10T00:00:00Z",
        action_status: "closed",
        edited_action: null,
        action_taken: "Replaced cylinder",
        after_repeat_rate: 0.2,
        officer_notes: "Verified in field",
        model_version: "nagrilens-v0.1.0",
      },
      store,
    );

    expect(next.interventions["INT-00001"].officer_decision).toBe("accepted");
    expect(next.auditLogs.length).toBe(1);
    expect(loadDemoState(store).auditLogs[0].entity_id).toBe("INT-00001");

    clearDemoState(store);
    expect(loadDemoState(store).auditLogs.length).toBe(0);
  });
});

describe("whatIf", () => {
  it("computes bounded repeat reduction estimates", () => {
    const cl: RootCauseCluster = {
      id: "CLU-00001",
      department: "Energy (DISCOM)",
      district: "Indore",
      block_ward: "Depalpur Block",
      category: "Power Outage",
      root_cause_type: "closure_without_resolution",
      root_cause_confidence: 0.95,
      root_cause_reasoning: "Phone closure",
      top_terms: ["transformer"],
      example_redacted_texts: ["Sample"],
      grievance_count: 100,
      repeat_rate: 0.8,
      reopen_rate: 0.6,
      sla_breach_rate: 0.05,
      closed_repeat_n_days_rate: 0.7,
      trend_slope: 2.0,
      window_start: null,
      window_end: null,
    };
    const est = estimateWhatIfImpact(cl, 80);
    expect(est.currentRepeats).toBe(80);
    expect(est.preventedLow).toBeLessThanOrEqual(est.preventedHigh);
    expect(est.postRateLow).toBeGreaterThanOrEqual(0.03);
  });
});

describe("api/health", () => {
  it("returns shadow_mode=true and synthetic corpus telemetry", async () => {
    const res = await healthGet();
    expect(res.status).toBe(200);
    const body = (await res.json()) as Record<string, unknown>;
    expect(body.status).toBe("ok");
    expect(body.shadow_mode).toBe(true);
    expect(body.data_mode).toBe("synthetic_deidentified");
    expect(body.total_grievances).toBe(20000);
  });
});
