"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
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
  MpGeoJson,
  OfficerRole,
  SnapshotData,
  TabId,
} from "@/lib/types";

const MpMap = dynamic(() => import("@/components/MpMap"), {
  ssr: false,
  loading: () => (
    <div className="card" style={{ height: "480px", display: "flex", alignItems: "center", justifyContent: "center" }}>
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

export default function HomePage() {
  const [snapshot, setSnapshot] = useState<SnapshotData | null>(null);
  const [geojson, setGeojson] = useState<MpGeoJson | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [lang, setLang] = useState<Lang>("en");
  const [tab, setTab] = useState<TabId>("overview");
  const [role, setRole] = useState<OfficerRole>("State Admin");
  const [roleScope, setRoleScope] = useState<string>("");
  const [searchText, setSearchText] = useState<string>("");

  const [ivOverrides, setIvOverrides] = useState<Record<string, Partial<InterventionRecord>>>({});
  const [demoAuditLogs, setDemoAuditLogs] = useState<AuditLogEntry[]>([]);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    const saved = loadDemoState();
    setIvOverrides(saved.interventions);
    setDemoAuditLogs(saved.auditLogs);

    Promise.all([fetch("/data/snapshot.json"), fetch("/data/mp_districts.geojson")])
      .then(async ([snapRes, geoRes]) => {
        if (!snapRes.ok || !geoRes.ok) {
          throw new Error(`Failed to load precomputed data (${snapRes.status} / ${geoRes.status})`);
        }
        const [snapJson, geoJson] = (await Promise.all([
          snapRes.json(),
          geoRes.json(),
        ])) as [SnapshotData, MpGeoJson];
        setSnapshot(snapJson);
        setGeojson(geoJson);
      })
      .catch((err: unknown) => {
        setLoadError(err instanceof Error ? err.message : "Failed to load snapshot");
      });
  }, []);

  const districts = useMemo(
    () => (snapshot ? Array.from(new Set(snapshot.geospatial.map((g) => g.district))).sort() : []),
    [snapshot],
  );
  const departments = useMemo(
    () => (snapshot ? Array.from(new Set(snapshot.hotspots.map((h) => h.department))).sort() : []),
    [snapshot],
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

  const mergedInterventions = useMemo(() => {
    if (!snapshot) return [];
    return snapshot.interventions.map((iv) => ({
      ...iv,
      ...(ivOverrides[iv.id] ?? {}),
    }));
  }, [snapshot, ivOverrides]);

  const mergedAuditLogs = useMemo(() => {
    if (!snapshot) return demoAuditLogs;
    return [...demoAuditLogs, ...snapshot.audit_logs];
  }, [demoAuditLogs, snapshot]);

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

  if (loadError) {
    return (
      <main id="main-content" className="main-area">
        <div className="card" role="alert">
          <h2>Unable to load Nagrilens MP Data</h2>
          <p>{loadError}</p>
        </div>
      </main>
    );
  }

  if (!snapshot || !geojson) {
    return (
      <main id="main-content" className="main-area" aria-busy="true">
        <div className="card">
          <h1>{s.appTitle}</h1>
          <p className="muted-text">Loading de-identified CM Helpline 181 intelligence snapshot...</p>
        </div>
      </main>
    );
  }

  const scopedGeo = filterByScope(snapshot.geospatial);
  const scopedGeoTs = filterByScope(snapshot.geospatial_timeseries);
  const scopedHotspots = filterByScope(snapshot.hotspots);
  const scopedClusters = filterByScope(snapshot.clusters).filter(
    (c) => !parsedSearch.rootCauseType || c.root_cause_type === parsedSearch.rootCauseType,
  );
  const scopedAlerts = filterByScope(snapshot.alerts);
  const scopedForecast = filterByScope(snapshot.forecast);
  const scopedInterventions = filterByScope(mergedInterventions);
  const scopedThreads = filterByScope(snapshot.threads);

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
      />

      <main id="main-content" className="main-area">
        <header style={{ marginBottom: "0.75rem" }}>
          <h1 style={{ margin: 0, fontSize: "1.6rem" }}>{s.appTitle}</h1>
          <p className="muted-text" style={{ margin: "0.2rem 0 0" }}>
            {s.appSubtitle}
          </p>
        </header>

        <GuardrailBanner lang={lang} role={role} roleScope={roleScope} />

        <nav className="tablist" role="tablist" aria-label="Dashboard sections">
          {TAB_ORDER.map((id) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              className="tab-btn"
              onClick={() => setTab(id)}
            >
              {s.tabs[id]}
            </button>
          ))}
        </nav>

        <div role="tabpanel">
          {tab === "overview" && (
            <>
              <KpiGrid
                lang={lang}
                overview={snapshot.overview}
                geoRows={scopedGeo}
                alertsCount={scopedAlerts.length}
                interventions={scopedInterventions}
              />
              <MpMap
                geoOverall={scopedGeo}
                geoTimeseries={scopedGeoTs}
                geojson={geojson}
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
                  model_version: snapshot.overview.model_version,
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
              impacts={snapshot.impacts}
              clusters={scopedClusters}
              lang={lang}
            />
          )}
          {tab === "quality" && (
            <QualityView windows={snapshot.resolution_quality} threads={scopedThreads} />
          )}
          {tab === "governance" && (
            <GovernanceView stats={snapshot.governance} auditLogs={mergedAuditLogs} />
          )}
        </div>
      </main>
    </div>
  );
}
