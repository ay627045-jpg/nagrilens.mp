export type Lang = "en" | "hi";

export type OfficerRole = "State Admin" | "District Officer" | "Department Officer";
export type AuthRole = OfficerRole | "Citizen";
export type SeverityTier = "Critical" | "High" | "Medium" | "Low";

export type TabId =
  | "overview"
  | "hotspots"
  | "clusters"
  | "alerts"
  | "interventions"
  | "impact"
  | "quality"
  | "governance";

export type MapMetric =
  | "priority_score"
  | "repeat_rate"
  | "reopen_rate"
  | "grievance_count"
  | "alert_count";

export interface OverviewMetrics {
  total_grievances: number;
  issue_threads_count: number;
  clusters_count: number;
  alerts_count: number;
  interventions_total: number;
  interventions_accepted: number;
  interventions_closed: number;
  overall_repeat_rate: number;
  overall_reopen_rate: number;
  overall_sla_breach_rate: number;
  avg_close_days: number;
  sla_target_days: number;
  actions_closed_rate: number;
  deltas: Record<string, number>;
  category_macro_f1: number | null;
  sub_category_macro_f1: number | null;
  shadow_mode: boolean;
  model_version: string;
}

export interface GeoPoint {
  district: string;
  block_ward: string;
  lat: number;
  lon: number;
  grievance_count: number;
  repeat_rate: number;
  reopen_rate: number;
  alert_count: number;
  top_department: string;
  top_issue: string;
  period?: string;
  avg_close_days?: number;
  top_issues?: string[];
  trend?: "up" | "down" | "flat";
  recency_days?: number;
  priority_score?: number;
  severity_tier?: SeverityTier;
}

export interface DistrictStatRow {
  district: string;
  grievance_count: number;
  repeat_rate: number;
  reopen_rate: number;
  avg_close_days: number;
  synthetic_population_lakh: number;
  complaints_per_lakh: number;
  alert_count: number;
}

export interface MonthlyTrendRow {
  month: string;
  count: number;
  repeat_count: number;
  repeat_rate: number;
}

export interface CategoryBreakdownRow {
  category: string;
  count: number;
  share_pct: number;
  repeat_rate: number;
}

export interface HotspotRow {
  district: string;
  block_ward: string;
  department: string;
  category: string;
  grievance_count: number;
  repeat_rate: number;
  reopen_rate: number;
  sla_breach_rate: number;
  alert_count: number;
  recency_days: number;
  priority_score: number;
  priority_tier: "High" | "Medium" | "Low";
  latest_created_at: string;
}

export interface WeeklyTrendPoint {
  week_start: string;
  count: number;
  repeat_count: number;
}

export interface RootCauseCluster {
  id: string;
  department: string;
  district: string;
  block_ward: string;
  category: string;
  root_cause_type: string;
  root_cause_confidence: number;
  root_cause_reasoning: string;
  top_terms: string[];
  example_redacted_texts: string[];
  grievance_count: number;
  repeat_rate: number;
  reopen_rate: number;
  sla_breach_rate: number;
  closed_repeat_n_days_rate: number;
  trend_slope: number;
  window_start: string | null;
  window_end: string | null;
  weekly_trend?: WeeklyTrendPoint[];
}

export interface EmergingAlert {
  id: string;
  department: string;
  district: string;
  block_ward: string;
  alert_date: string;
  baseline_count: number;
  observed_count: number;
  z_score: number;
  severity: "critical" | "high" | "medium" | string;
  summary: string;
  cluster_id: string | null;
  planted_pattern_id?: string | null;
  pattern_start_date?: string | null;
  time_to_detect_days?: number | null;
}

export interface ForecastRow {
  district: string;
  block_ward: string;
  department: string;
  recent_14d_count: number;
  baseline_14d_count: number;
  forecast_next_28d_repeat_risk: number;
  predicted_repeat_complaints_next_4w: number;
  risk_tier: "High" | "Medium" | "Low";
  trend_direction: "Rising" | "Declining" | "Stable" | string;
}

export interface InterventionRecord {
  id: string;
  cluster_id: string;
  alert_id: string | null;
  department: string;
  district: string;
  block_ward: string;
  root_cause_type: string;
  recommended_action: string;
  explanation: string;
  confidence_score: number;
  human_review_required: boolean;
  source: string;
  officer_decision: "pending" | "accepted" | "rejected" | "edited";
  edited_action: string | null;
  action_taken: string | null;
  action_status: "pending" | "in_progress" | "closed";
  action_owner: string | null;
  due_date: string | null;
  before_repeat_rate: number;
  after_repeat_rate: number | null;
  updated_at: string;
}

export interface ImpactSeriesPoint {
  week: string;
  phase: string;
  treated_repeat_rate: number;
  control_repeat_rate: number;
  treated_count: number;
}

export interface ImpactAnalysis {
  intervention_id: string;
  cluster_id: string;
  department: string;
  treated_block: string;
  control_blocks: string[];
  treated_before_rate: number;
  treated_after_rate: number | null;
  control_before_rate: number;
  control_after_rate: number;
  did_effect_pp: number | null;
  weekly_series: ImpactSeriesPoint[];
  confidence_note: string;
}

export interface QualityBreakdown {
  group_key: string;
  total_count: number;
  closed_count: number;
  reopen_rate: number;
  repeat_rate: number;
  median_close_days: number;
  p90_close_days: number;
  sla_target_days: number;
  sla_breach_rate: number;
  closed_repeated_within_n_days_rate: number;
}

export interface CategoryReopenItem {
  category: string;
  total: number;
  reopened: number;
  reopen_rate: number;
}

export interface ResolutionQualityWindow {
  overall: QualityBreakdown;
  by_department: QualityBreakdown[];
  top_hotspot_locations: QualityBreakdown[];
  reopen_by_category: CategoryReopenItem[];
  repeat_window_days: number;
}

export interface IssueThread {
  id: string;
  department: string;
  district: string;
  block_ward: string;
  category: string;
  representative_text: string;
  grievance_count: number;
  repeat_count: number;
  first_seen_at: string;
  last_seen_at: string;
}

export interface GovernanceStats {
  total_grievances: number;
  pii_redacted_totals: Record<string, number>;
  total_audit_events: number;
  shadow_mode: boolean;
  model_version: string;
}

export interface AuditLogEntry {
  id: number;
  timestamp: string;
  event_type: string;
  entity_id: string;
  model_version: string;
  inputs_hash: string;
  confidence_score: number | null;
  human_review_required: boolean;
  officer_decision: string | null;
  officer_notes?: string | null;
  shadow_mode: boolean;
}

export interface EvaluationSummary {
  category_macro_f1: number;
  sub_category_macro_f1: number;
  planted_recall: number;
  root_cause_accuracy: number;
  simulated_acceptance_rate: number;
  simulated_closure_rate: number;
  before_repeat_rate: number;
  after_repeat_rate: number;
  mean_time_to_detect_days: number | null;
  per_language_f1?: Record<string, number>;
  cluster_purity?: number;
  planted_cluster_purity?: number;
}

export interface SnapshotData {
  overview: OverviewMetrics;
  evaluation?: EvaluationSummary;
  geospatial: GeoPoint[];
  geospatial_timeseries: GeoPoint[];
  district_stats?: DistrictStatRow[];
  statistics_summary?: {
    monthly_trend: MonthlyTrendRow[];
    category_breakdown: CategoryBreakdownRow[];
  };
  hotspots: HotspotRow[];
  clusters: RootCauseCluster[];
  alerts: EmergingAlert[];
  forecast: ForecastRow[];
  interventions: InterventionRecord[];
  impacts: Record<string, ImpactAnalysis>;
  resolution_quality: Record<"7" | "14" | "30", ResolutionQualityWindow>;
  threads: IssueThread[];
  governance: GovernanceStats;
  audit_logs: AuditLogEntry[];
}

export interface MpDistrictFeature {
  type: "Feature";
  properties: {
    district: string;
    dt_code?: string;
    st_nm?: string;
  };
  geometry: {
    type: "Polygon" | "MultiPolygon";
    coordinates: unknown;
  };
}

export interface MpGeoJson {
  type: "FeatureCollection";
  features: MpDistrictFeature[];
}
