import type { Lang, RootCauseCluster, TabId } from "./types";

interface UiStrings {
  appTitle: string;
  appSubtitle: string;
  shadowBanner: string;
  demoModeBadge: string;
  syntheticBadge: string;
  roleLabel: string;
  langLabel: string;
  searchLabel: string;
  searchPlaceholder: string;
  humanReview: string;
  tabs: Record<TabId, string>;
  kpis: {
    total: string;
    repeat: string;
    reopen: string;
    closeVsSla: string;
    alerts: string;
    actionsClosed: string;
  };
  rootCauses: Record<string, string>;
  noData: string;
}

export const STRINGS: Record<Lang, UiStrings> = {
  en: {
    appTitle: "Nagrilens MP — CM Helpline 181 Intelligence",
    appSubtitle: "Root-Cause Diagnosis & Repeat-Complaint Prevention Decision Support",
    shadowBanner:
      "SHADOW MODE: System only recommends, no automated action against citizens or officers. Aggregated block/ward locations only.",
    demoModeBadge: "Demo Mode (localStorage)",
    syntheticBadge: "Demo data - synthetic (20,000 de-identified records)",
    roleLabel: "Officer Role View",
    langLabel: "Language / भाषा",
    searchLabel: "Smart Query Search",
    searchPlaceholder: "e.g. Indore water supply repeat complaints",
    humanReview: "Human review required",
    tabs: {
      overview: "Overview & MP Map",
      hotspots: "Hotspots & Priority",
      clusters: "Root-Cause Clusters",
      alerts: "Alerts & Forecast",
      interventions: "Interventions",
      impact: "Impact (DiD)",
      quality: "Resolution Quality",
      governance: "Governance & Audit",
    },
    kpis: {
      total: "Total Grievances",
      repeat: "Repeat Rate",
      reopen: "Reopen Rate",
      closeVsSla: "Avg Close vs. SLA",
      alerts: "Active Alerts",
      actionsClosed: "Actions Closed %",
    },
    rootCauses: {
      infrastructure_fault: "Infrastructure Fault",
      closure_without_resolution: "Closure Without Resolution",
      resource_gap: "Resource / Staffing Gap",
      process_failure: "Process / Portal Failure",
      coordination_gap: "Inter-Dept Coordination Gap",
    },
    noData: "No aggregated records match the active role or search filters.",
  },
  hi: {
    appTitle: "नागरीलेंस म.प्र. — सीएम हेल्पलाइन 181 इंटेलिजेंस",
    appSubtitle: "मूल कारण पहचान और दोहराई जाने वाली शिकायतों की रोकथाम हेतु निर्णय-सहायता",
    shadowBanner:
      "शैडो मोड सक्रिय: सिस्टम केवल सुझाव देता है, कोई स्वचालित कार्रवाई नहीं। केवल ब्लॉक/वार्ड स्तर का समेकित डेटा।",
    demoModeBadge: "डेमो मोड (localStorage)",
    syntheticBadge: "डेमो डेटा - सिंथेटिक (20,000 अनाम शिकायतें)",
    roleLabel: "अधिकारी भूमिका दृश्य",
    langLabel: "भाषा / Language",
    searchLabel: "स्मार्ट खोज (प्राकृतिक भाषा)",
    searchPlaceholder: "जैसे: Indore water supply repeat complaints",
    humanReview: "मानव समीक्षा आवश्यक",
    tabs: {
      overview: "सारांश एवं म.प्र. मानचित्र",
      hotspots: "हॉटस्पॉट और प्राथमिकता",
      clusters: "मूल-कारण क्लस्टर",
      alerts: "अलर्ट और पूर्वानुमान",
      interventions: "सुधारात्मक हस्तक्षेप",
      impact: "प्रभाव विश्लेषण (DiD)",
      quality: "निराकरण गुणवत्ता",
      governance: "शासन एवं ऑडिट लॉग",
    },
    kpis: {
      total: "कुल शिकायतें",
      repeat: "दोहराव दर (Repeat)",
      reopen: "पुनः खुलने की दर",
      closeVsSla: "औसत निराकरण बनाम SLA",
      alerts: "सक्रिय अलर्ट",
      actionsClosed: "पूर्ण कार्रवाई %",
    },
    rootCauses: {
      infrastructure_fault: "बुनियादी ढांचा खराबी",
      closure_without_resolution: "बिना समाधान बंद (फर्जी क्लोजर)",
      resource_gap: "संसाधन / स्टाफ की कमी",
      process_failure: "प्रक्रिया / पोर्टल त्रुटि",
      coordination_gap: "अंतर-विभागीय समन्वय कमी",
    },
    noData: "चयनित भूमिका या फ़िल्टर के लिए कोई समेकित डेटा उपलब्ध नहीं है।",
  },
};

export function rcLabel(rcType: string, lang: Lang): string {
  return STRINGS[lang].rootCauses[rcType] ?? rcType;
}

export function formatClusterSummary(cl: RootCauseCluster, lang: Lang): string {
  const rc = rcLabel(cl.root_cause_type, lang);
  const terms = cl.top_terms.slice(0, 4).join(", ") || "N/A";
  const rep = `${(cl.repeat_rate * 100).toFixed(0)}%`;
  const reo = `${(cl.reopen_rate * 100).toFixed(0)}%`;
  const sla = `${(cl.sla_breach_rate * 100).toFixed(0)}%`;

  if (lang === "hi") {
    return `${cl.district} के ${cl.block_ward} (${cl.department}) में ${cl.grievance_count} शिकायतों का क्लस्टर। संभावित मूल कारण: ${rc} (दोहराव ${rep}, पुनः खुलना ${reo}, SLA उल्लंघन ${sla})। प्रमुख शब्द: ${terms}।`;
  }
  return `Cluster of ${cl.grievance_count} complaints in ${cl.block_ward}, ${cl.district} (${cl.department}). Likely root cause: ${rc} (repeat ${rep}, reopen ${reo}, SLA breach ${sla}). Top terms: ${terms}.`;
}
