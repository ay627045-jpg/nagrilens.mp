"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import type { SessionPayload } from "@/lib/auth";
import { GuardrailBanner } from "@/components/GuardrailBanner";
import { KpiGrid } from "@/components/KpiGrid";
import { Sidebar } from "@/components/Sidebar";
import { WhatIfPanel } from "@/components/WhatIfPanel";
import { AlertsView } from "@/components/views/AlertsView";
import { ClustersView } from "@/components/views/ClustersView";
import { GovernanceView } from "@/components/views/GovernanceView";
import { HotspotsView } from "@/components/views/HotspotsView";
import { ImpactView } from "@/components/views/ImpactView";
import { InterventionsView } from "@/components/views/InterventionsView";
import { QualityView } from "@/components/views/QualityView";
import { STRINGS } from "@/lib/i18n";
import { parseNlQuery } from "@/lib/searchParser";
import { clearDemoState, loadDemoState, saveOfficerDecision } from "@/lib/storage";
import type {
  AuditLogEntry,
  InterventionRecord,
  Lang,
  OfficerRole,
  ResolutionQualityWindow,
  SnapshotData,
  TabId,
} from "@/lib/types";

const MpMap = dynamic(() => import("@/components/MpMap"), {
  ssr: false,
  loading: () => (
    <div
      className="card"
      style={{ height: "480px", display: "flex", alignItems: "center", justifyContent: "center" }}
    >
      Loading Bhopal-centered Madhya Pradesh map...
    </div>
  ),
});

const TAB_ORDER: TabId[] = [
  "overview",
  "hotspots",
  "clusters",
  "alerts",
  "interventions",
  "impact",
  "quality",
  "governance",
];

interface DashboardClientProps {
  initialSnapshot: SnapshotData;
  initialSession?: SessionPayload | null;
}

export function DashboardClient({ initialSnapshot, initialSession = null }: DashboardClientProps) {
  const router = useRouter();
  const initialOfficerRole: OfficerRole =
    initialSession && initialSession.role !== "Citizen" ? initialSession.role : "State Admin";
  const initialScope =
    initialOfficerRole === "District Officer"
      ? (initialSession?.scopeDistrict ?? "")
      : initialOfficerRole === "Department Officer"
        ? (initialSession?.scopeDepartment ?? "")
        : "";

  const [lang, setLang] = useState<Lang>("en");
  const [tab, setTab] = useState<TabId>("overview");
  const [role, setRole] = useState<OfficerRole>(initialOfficerRole);
  const [roleScope, setRoleScope] = useState<string>(initialScope);
  const [searchText, setSearchText] = useState<string>("");

  const [ivOverrides, setIvOverrides] = useState<Record<string, Partial<InterventionRecord>>>({});
  const [demoAuditLogs, setDemoAuditLogs] = useState<AuditLogEntry[]>([]);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    const saved = loadDemoState();
    setIvOverrides(saved.interventions);
    setDemoAuditLogs(saved.auditLogs);
  }, []);

  const districts = useMemo(
    () => Array.from(new Set(initialSnapshot.geospatial.map((g) => g.district))).sort(),
    [initialSnapshot],
  );
  const departments = useMemo(
    () => Array.from(new Set(initialSnapshot.hotspots.map((h) => h.department))).sort(),
    [initialSnapshot],
  );

  const parsedSearch = useMemo(() => parseNlQuery(searchText, districts), [searchText, districts]);

  const effectiveDistrict =
    (role === "District Officer" ? roleScope : null) ?? parsedSearch.district;
  const effectiveDepartment =
    (role === "Department Officer" ? roleScope : null) ?? parsedSearch.department;

  const filterByScope = <T extends { district: string; department?: string; top_department?: string }>(
    rows: T[],
  ): T[] =>
    rows.filter((r) => {
      const dept = r.department ?? r.top_department ?? "";
      return (
        (!effectiveDistrict || r.district === effectiveDistrict) &&
        (!effectiveDepartment || dept === effectiveDepartment)
      );
    });

  const mergedInterventions = useMemo(
    () =>
      initialSnapshot.interventions.map((iv) => ({
        ...iv,
        ...(ivOverrides[iv.id] ?? {}),
      })),
    [initialSnapshot, ivOverrides],
  );

  const mergedAuditLogs = useMemo(
    () => [...demoAuditLogs, ...initialSnapshot.audit_logs],
    [demoAuditLogs, initialSnapshot],
  );

  const s = STRINGS[lang];

  function handleRoleChange(nextRole: OfficerRole) {
    setRole(nextRole);
    if (nextRole === "District Officer") {
      setRoleScope(districts[0] ?? "");
    } else if (nextRole === "Department Officer") {
      setRoleScope(departments[0] ?? "");
    } else {
      setRoleScope("");
    }
  }

  function handleTabKeyDown(e: React.KeyboardEvent<HTMLButtonElement>, idx: number) {
    let nextIdx: number | null = null;
    if (e.key === "ArrowRight") nextIdx = (idx + 1) % TAB_ORDER.length;
    else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + TAB_ORDER.length) % TAB_ORDER.length;
    else if (e.key === "Home") nextIdx = 0;
    else if (e.key === "End") nextIdx = TAB_ORDER.length - 1;

    if (nextIdx !== null) {
      e.preventDefault();
      setTab(TAB_ORDER[nextIdx]);
      tabRefs.current[nextIdx]?.focus();
    }
  }

  const scopedGeo = filterByScope(initialSnapshot.geospatial);
  const scopedGeoTs = filterByScope(initialSnapshot.geospatial_timeseries);
  const scopedHotspots = filterByScope(initialSnapshot.hotspots);
  const scopedClusters = filterByScope(initialSnapshot.clusters).filter(
    (c) => !parsedSearch.rootCauseType || c.root_cause_type === parsedSearch.rootCauseType,
  );
  const scopedAlerts = filterByScope(initialSnapshot.alerts);
  const scopedForecast = filterByScope(initialSnapshot.forecast);
  const scopedInterventions = filterByScope(mergedInterventions);
  const scopedThreads = filterByScope(initialSnapshot.threads);

  // Filter resolution quality hotspot locations by active scope while keeping dept benchmarks visible
  const scopedQualityWindows = useMemo(() => {
    const out = {} as Record<"7" | "14" | "30", ResolutionQualityWindow>;
    (["7", "14", "30"] as const).forEach((k) => {
      const w = initialSnapshot.resolution_quality[k];
      out[k] = {
        ...w,
        by_department: effectiveDepartment
          ? w.by_department.filter((d) => d.group_key === effectiveDepartment)
          : w.by_department,
        top_hotspot_locations: effectiveDistrict
          ? w.top_hotspot_locations.filter((loc) =>
              loc.group_key.startsWith(`${effectiveDistrict} ::`),
            )
          : w.top_hotspot_locations,
      };
    });
    return out;
  }, [effectiveDepartment, effectiveDistrict, initialSnapshot.resolution_quality]);

  return (
    <div className="app-shell">
      <Sidebar
        lang={lang}
        onLangChange={setLang}
        role={role}
        onRoleChange={handleRoleChange}
        roleScope={roleScope}
        onRoleScopeChange={setRoleScope}
        districts={districts}
        departments={departments}
        searchText={searchText}
        onSearchTextChange={setSearchText}
        parsedSearch={parsedSearch}
        lockedSession={initialSession}
      />

      <main id="main-content" className="main-area">
        <header style={{ marginBottom: "0.75rem", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", alignItems: "center" }}>
          <div>
            <h1 style={{ margin: 0, fontSize: "1.6rem" }}>{s.appTitle}</h1>
            <p className="muted-text" style={{ margin: "0.2rem 0 0" }}>
              {s.appSubtitle}
            </p>
          </div>
          <nav className="btn-row" aria-label="Primary site navigation">
            <Link href="/statistics" className="btn" style={{ textDecoration: "none" }}>
              📈 {lang === "hi" ? "सांख्यिकी" : "Statistics"}
            </Link>
            <Link href="/scorecard" className="btn" style={{ textDecoration: "none" }}>
              📊 {lang === "hi" ? "स्कोरकार्ड" : "Scorecard"}
            </Link>
            {initialSession ? (
              <button
                type="button"
                className="btn"
                onClick={async () => {
                  await fetch("/api/auth/logout", { method: "POST" });
                  router.push("/login");
                  router.refresh();
                }}
              >
                {lang === "hi" ? "लॉगआउट" : `Sign Out (${initialSession.name.split(" ")[0]})`}
              </button>
            ) : (
              <Link href="/login" className="btn btn-primary" style={{ textDecoration: "none" }}>
                🔐 {lang === "hi" ? "भूमिका लॉगिन" : "Role Login"}
              </Link>
            )}
          </nav>
        </header>

        <GuardrailBanner lang={lang} role={role} roleScope={roleScope} />

        <nav className="tablist" role="tablist" aria-label="Dashboard sections">
          {TAB_ORDER.map((id, idx) => (
            <button
              key={id}
              ref={(el) => {
                tabRefs.current[idx] = el;
              }}
              id={`tab-${id}`}
              type="button"
              role="tab"
              aria-selected={tab === id}
              aria-controls={`panel-${id}`}
              tabIndex={tab === id ? 0 : -1}
              className="tab-btn"
              onClick={() => setTab(id)}
              onKeyDown={(e) => handleTabKeyDown(e, idx)}
            >
              {s.tabs[id]}
            </button>
          ))}
        </nav>

        <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`}>
          {tab === "overview" && (
            <>
              <KpiGrid
                lang={lang}
                overview={initialSnapshot.overview}
                geoRows={scopedGeo}
                alertsCount={scopedAlerts.length}
                interventions={scopedInterventions}
              />
              <section className="card" aria-label="Repeat complaint prevention loop">
                <div className="controls-grid" style={{ marginBottom: 0 }}>
                  <div>
                    <strong>1. Detect Threads</strong>
                    <div className="muted-text">
                      {initialSnapshot.overview.issue_threads_count.toLocaleString()} duplicate threads linked across EN/HI/Hinglish
                    </div>
                  </div>
                  <div>
                    <strong>2. Diagnose Root Cause</strong>
                    <div className="muted-text">
                      {initialSnapshot.overview.clusters_count} HDBSCAN clusters across 5 failure classes (6/6 planted recall)
                    </div>
                  </div>
                  <div>
                    <strong>3. Recommend Action</strong>
                    <div className="muted-text">
                      Playbook + confidence + &ldquo;Human review required&rdquo; in strict shadow mode
                    </div>
                  </div>
                  <div>
                    <strong>4. Reduce Repeats</strong>
                    <div className="muted-text">
                      {initialSnapshot.evaluation
                        ? `${(initialSnapshot.evaluation.before_repeat_rate * 100).toFixed(1)}% → ${(initialSnapshot.evaluation.after_repeat_rate * 100).toFixed(1)}% simulated repeat drop (${initialSnapshot.evaluation.mean_time_to_detect_days ?? 0}d mean TTD)`
                        : "Before/after repeat tracking via matched control wards (DiD)"}
                    </div>
                  </div>
                </div>
              </section>
              <MpMap
                geoOverall={scopedGeo}
                geoTimeseries={scopedGeoTs}
                lang={lang}
                forcedDistrict={effectiveDistrict}
              />
              <WhatIfPanel clusters={scopedClusters} lang={lang} />
            </>
          )}

          {tab === "hotspots" && <HotspotsView rows={scopedHotspots} />}
          {tab === "clusters" && <ClustersView clusters={scopedClusters} lang={lang} />}
          {tab === "alerts" && <AlertsView alerts={scopedAlerts} forecast={scopedForecast} />}
          {tab === "interventions" && (
            <InterventionsView
              interventions={scopedInterventions}
              lang={lang}
              onSaveDecision={(base, payload) => {
                const next = saveOfficerDecision(base, {
                  ...payload,
                  model_version: initialSnapshot.overview.model_version,
                });
                setIvOverrides(next.interventions);
                setDemoAuditLogs(next.auditLogs);
              }}
              onResetDemo={() => {
                clearDemoState();
                setIvOverrides({});
                setDemoAuditLogs([]);
              }}
            />
          )}
          {tab === "impact" && (
            <ImpactView
              interventions={scopedInterventions}
              impacts={initialSnapshot.impacts}
              clusters={scopedClusters}
              evaluation={initialSnapshot.evaluation}
              lang={lang}
            />
          )}
          {tab === "quality" && (
            <QualityView windows={scopedQualityWindows} threads={scopedThreads} />
          )}
          {tab === "governance" && (
            <GovernanceView
              stats={initialSnapshot.governance}
              auditLogs={mergedAuditLogs}
              overview={initialSnapshot.overview}
              evaluation={initialSnapshot.evaluation}
              lang={lang}
            />
          )}
        </div>

        <footer
          role="contentinfo"
          aria-label="System data and shadow-mode footer"
          className="card"
          style={{
            marginTop: "1.25rem",
            marginBottom: 0,
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            gap: "0.5rem",
            fontSize: "0.8rem",
          }}
        >
          <span>
            <strong>Demo data - synthetic</strong> | Aggregated block/ward analytics only (zero PII)
          </span>
          <span className="muted-text">
            Model {initialSnapshot.overview.model_version} &middot; Shadow Mode Enforced &middot;{" "}
            <Link href="/scorecard">Scorecard</Link> &middot;{" "}
            <a href="/api/health">/api/health</a> &middot;{" "}
            <a
              href="https://github.com/ay627045-jpg/nagrilens.mp"
              target="_blank"
              rel="noopener noreferrer"
            >
              GitHub
            </a>
          </span>
        </footer>
      </main>
    </div>
  );
}
