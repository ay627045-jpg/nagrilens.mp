import type { MapMetric } from "./types";

export interface ParsedSearchQuery {
  rawQuery: string;
  district: string | null;
  department: string | null;
  category: string | null;
  rootCauseType: string | null;
  metricFocus: MapMetric | null;
  daysWindow: number | null;
  keywords: string[];
  tags: string[];
}

const DEPT_ALIASES: Record<string, string> = {
  phed: "PHED",
  water: "PHED",
  paani: "PHED",
  pani: "PHED",
  handpump: "PHED",
  pipeline: "PHED",
  "nal jal": "PHED",
  energy: "Energy (DISCOM)",
  discom: "Energy (DISCOM)",
  electricity: "Energy (DISCOM)",
  power: "Energy (DISCOM)",
  bijli: "Energy (DISCOM)",
  transformer: "Energy (DISCOM)",
  voltage: "Energy (DISCOM)",
  meter: "Energy (DISCOM)",
  urban: "Urban Development",
  municipal: "Urban Development",
  drain: "Urban Development",
  nali: "Urban Development",
  garbage: "Urban Development",
  sanitation: "Urban Development",
  streetlight: "Urban Development",
  food: "Food & Civil Supplies",
  ration: "Food & Civil Supplies",
  pds: "Food & Civil Supplies",
  ekyc: "Food & Civil Supplies",
  revenue: "Revenue",
  namantaran: "Revenue",
  mutation: "Revenue",
  certificate: "Revenue",
  pwd: "PWD",
  road: "PWD",
  pothole: "PWD",
  trench: "PWD",
  health: "Health",
  doctor: "Health",
  phc: "Health",
  medicine: "Health",
};

const CATEGORY_ALIASES: Record<string, string> = {
  "water supply": "Drinking Water Supply",
  "drinking water": "Drinking Water Supply",
  handpump: "Drinking Water Supply",
  "nal jal": "Rural Water Scheme",
  "power outage": "Power Outage",
  transformer: "Power Outage",
  voltage: "Power Outage",
  bill: "Billing & Metering",
  meter: "Billing & Metering",
  drain: "Sanitation & Drainage",
  garbage: "Sanitation & Drainage",
  streetlight: "Street Lighting",
  ration: "PDS & Ration",
  ekyc: "PDS & Ration",
  mutation: "Land & Certificates",
  certificate: "Land & Certificates",
  road: "Roads & Bridges",
  pothole: "Roads & Bridges",
  health: "Primary Healthcare",
  doctor: "Primary Healthcare",
};

const ROOT_CAUSE_ALIASES: Record<string, string> = {
  "fake closure": "closure_without_resolution",
  "without visit": "closure_without_resolution",
  phone: "closure_without_resolution",
  staff: "resource_gap",
  lineman: "resource_gap",
  vacant: "resource_gap",
  portal: "process_failure",
  ekyc: "process_failure",
  coordination: "coordination_gap",
  noc: "coordination_gap",
  infrastructure: "infrastructure_fault",
  broken: "infrastructure_fault",
};

const STOP_WORDS = new Set([
  "complaints",
  "complaint",
  "issues",
  "issue",
  "in",
  "for",
  "of",
  "the",
  "last",
  "past",
  "days",
  "show",
  "me",
]);

function escapeRegex(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export function parseNlQuery(query: string, availableDistricts: string[]): ParsedSearchQuery {
  const raw = (query || "").trim();
  if (!raw) {
    return {
      rawQuery: "",
      district: null,
      department: null,
      category: null,
      rootCauseType: null,
      metricFocus: null,
      daysWindow: null,
      keywords: [],
      tags: [],
    };
  }

  const low = raw.toLowerCase();
  const tags: string[] = [];

  let district: string | null = null;
  for (const d of availableDistricts) {
    if (new RegExp(`\\b${escapeRegex(d.toLowerCase())}\\b`).test(low)) {
      district = d;
      tags.push(`District: ${d}`);
      break;
    }
  }

  let department: string | null = null;
  for (const alias of Object.keys(DEPT_ALIASES).sort((a, b) => b.length - a.length)) {
    if (new RegExp(`\\b${escapeRegex(alias)}\\b`).test(low)) {
      department = DEPT_ALIASES[alias];
      tags.push(`Dept: ${department}`);
      break;
    }
  }

  let category: string | null = null;
  for (const alias of Object.keys(CATEGORY_ALIASES).sort((a, b) => b.length - a.length)) {
    if (low.includes(alias)) {
      category = CATEGORY_ALIASES[alias];
      tags.push(`Category: ${category}`);
      break;
    }
  }

  let rootCauseType: string | null = null;
  for (const [alias, rc] of Object.entries(ROOT_CAUSE_ALIASES)) {
    if (low.includes(alias)) {
      rootCauseType = rc;
      tags.push(`Root Cause: ${rc}`);
      break;
    }
  }

  let metricFocus: MapMetric | null = null;
  if (low.includes("reopen")) {
    metricFocus = "reopen_rate";
    tags.push("Metric: reopen_rate");
  } else if (low.includes("repeat") || low.includes("recurring")) {
    metricFocus = "repeat_rate";
    tags.push("Metric: repeat_rate");
  } else if (low.includes("alert") || low.includes("spike")) {
    metricFocus = "alert_count";
    tags.push("Metric: alert_count");
  }

  let daysWindow: number | null = null;
  const mDays = low.match(/\b(?:last|past)\s+(\d{1,3})\s+days?\b/);
  if (mDays) {
    daysWindow = Number.parseInt(mDays[1], 10);
    tags.push(`Window: ${daysWindow}d`);
  }

  const consumedDist = district ? district.toLowerCase() : "";
  const keywords = (low.match(/[a-z0-9\u0900-\u097F]+/g) || [])
    .filter((tok) => !STOP_WORDS.has(tok) && tok !== consumedDist && !/^\d+$/.test(tok))
    .slice(0, 6);

  return {
    rawQuery: raw,
    district,
    department,
    category,
    rootCauseType,
    metricFocus,
    daysWindow,
    keywords,
    tags,
  };
}
