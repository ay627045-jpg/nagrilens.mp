import type { RootCauseCluster } from "./types";

export interface WhatIfEstimate {
  currentRepeats: number;
  preventedLow: number;
  preventedHigh: number;
  postRateLow: number;
  postRateHigh: number;
}

const REDUCTION_RANGES: Record<string, [number, number]> = {
  closure_without_resolution: [0.45, 0.7],
  infrastructure_fault: [0.4, 0.65],
  process_failure: [0.35, 0.6],
  resource_gap: [0.3, 0.55],
  coordination_gap: [0.35, 0.58],
};

export function estimateWhatIfImpact(cluster: RootCauseCluster, coveragePct: number): WhatIfEstimate {
  const clamped = Math.min(100, Math.max(0, coveragePct));
  const currentRepeats = Math.round(cluster.grievance_count * cluster.repeat_rate);
  const [lowEff, highEff] = REDUCTION_RANGES[cluster.root_cause_type] ?? [0.3, 0.5];
  const cov = clamped / 100;

  return {
    currentRepeats,
    preventedLow: Math.round(currentRepeats * lowEff * cov),
    preventedHigh: Math.round(currentRepeats * highEff * cov),
    postRateLow: Math.max(0.03, cluster.repeat_rate * (1 - highEff * cov)),
    postRateHigh: Math.max(0.05, cluster.repeat_rate * (1 - lowEff * cov)),
  };
}
