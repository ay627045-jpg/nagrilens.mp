"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import type { GeoPoint, Lang } from "@/lib/types";

export interface PublicAreaAction {
  district: string;
  block_ward: string;
  department: string;
  root_cause_type: string;
  recommended_action: string;
  action_status: string;
}

export function CitizenPortalClient({
  userName,
  defaultDistrict,
  areaRows,
  areaActions,
}: {
  userName: string;
  defaultDistrict: string;
  areaRows: GeoPoint[];
  areaActions: PublicAreaAction[];
}) {
  const router = useRouter();
  const [lang, setLang] = useState<Lang>("en");

  const districts = useMemo(
    () => Array.from(new Set(areaRows.map((a) => a.district))).sort(),
    [areaRows],
  );
  const [selectedDistrict, setSelectedDistrict] = useState<string>(
    districts.includes(defaultDistrict) ? defaultDistrict : (districts[0] ?? "Bhopal"),
  );

  const blocks = useMemo(
    () =>
      areaRows
        .filter((a) => a.district === selectedDistrict)
        .map((a) => a.block_ward)
        .sort(),
    [areaRows, selectedDistrict],
  );
  const [selectedBlock, setSelectedBlock] = useState<string>(blocks[0] ?? "");

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    if (!blocks.includes(selectedBlock)) {
      setSelectedBlock(blocks[0] ?? "");
    }
  }, [blocks, selectedBlock]);

  const activeArea =
    areaRows.find((a) => a.district === selectedDistrict && a.block_ward === selectedBlock) ??
    areaRows[0];

  const matchingActions = areaActions.filter(
    (act) =>
      act.district === selectedDistrict &&
      (!selectedBlock || act.block_ward === selectedBlock),
  );

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
    router.refresh();
  }

  return (
    <main id="main-content" className="main-area" style={{ maxWidth: "980px", margin: "0 auto" }}>
      <header
        style={{
          marginBottom: "1rem",
          display: "flex",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "0.75rem",
          alignItems: "center",
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "1.55rem" }}>
            {lang === "hi"
              ? "नागरीलेंस म.प्र. — नागरिक क्षेत्र स्थिति पोर्टल"
              : "Nagrilens MP — Citizen Area Status"}
          </h1>
          <p className="muted-text" style={{ margin: "0.2rem 0 0" }}>
            {lang === "hi"
              ? `स्वागत है, ${userName} — अपने ब्लॉक/वार्ड में दोहराई जा रही समस्याओं और की जा रही कार्यवाही की स्थिति देखें।`
              : `Welcome, ${userName} — View aggregated recurring issues and preventive action status in your area.`}
          </p>
        </div>

        <div className="btn-row" role="group" aria-label="Language and session controls">
          <button
            type="button"
            className={`btn ${lang === "en" ? "btn-primary" : ""}`}
            aria-pressed={lang === "en"}
            onClick={() => setLang("en")}
          >
            English
          </button>
          <button
            type="button"
            className={`btn ${lang === "hi" ? "btn-primary" : ""}`}
            aria-pressed={lang === "hi"}
            onClick={() => setLang("hi")}
          >
            हिन्दी
          </button>
          <Link href="/statistics" className="btn" style={{ textDecoration: "none" }}>
            {lang === "hi" ? "राज्य सांख्यिकी" : "State Statistics"}
          </Link>
          <button type="button" className="btn" onClick={handleLogout}>
            {lang === "hi" ? "लॉगआउट" : "Sign Out"}
          </button>
        </div>
      </header>

      <section className="card" aria-label="Select your district and block">
        <div className="controls-grid" style={{ marginBottom: 0 }}>
          <div>
            <label htmlFor="citizen-dist" className="field-label">
              {lang === "hi" ? "अपना ज़िला चुनें" : "Your District"}
            </label>
            <select
              id="citizen-dist"
              className="input-control"
              value={selectedDistrict}
              onChange={(e) => setSelectedDistrict(e.target.value)}
            >
              {districts.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="citizen-block" className="field-label">
              {lang === "hi" ? "अपना ब्लॉक / वार्ड चुनें" : "Your Block / Ward"}
            </label>
            <select
              id="citizen-block"
              className="input-control"
              value={selectedBlock}
              onChange={(e) => setSelectedBlock(e.target.value)}
            >
              {blocks.map((b) => (
                <option key={b} value={b}>
                  {b}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      {activeArea && (
        <section className="card" aria-label="Area grievance summary">
          <h2 style={{ marginTop: 0 }}>
            {lang === "hi"
              ? `आपके क्षेत्र में दोहराई जाने वाली समस्याएँ — ${activeArea.district} / ${activeArea.block_ward}`
              : `Recurring Issues in Your Area — ${activeArea.district} / ${activeArea.block_ward}`}
          </h2>
          <div className="kpi-grid">
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">{lang === "hi" ? "कुल शिकायतें" : "Total Complaints"}</div>
              <div className="kpi-val">{activeArea.grievance_count.toLocaleString()}</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">{lang === "hi" ? "दोहराव दर" : "Repeat Rate"}</div>
              <div className="kpi-val">{(activeArea.repeat_rate * 100).toFixed(1)}%</div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">{lang === "hi" ? "औसत समाधान समय" : "Avg Resolution Time"}</div>
              <div className="kpi-val">
                {activeArea.avg_close_days != null ? `${activeArea.avg_close_days}d` : "—"}
              </div>
            </div>
            <div className="card" style={{ marginBottom: 0, background: "#0b0f19" }}>
              <div className="muted-text">{lang === "hi" ? "प्रमुख विभाग" : "Main Department"}</div>
              <div className="kpi-val" style={{ fontSize: "1.1rem" }}>
                {activeArea.top_department}
              </div>
            </div>
          </div>

          <div>
            <strong>{lang === "hi" ? "प्रमुख दोहराई जाने वाली समस्याएँ:" : "Top Recurring Issues:"}</strong>
            <ul style={{ margin: "0.4rem 0 0", paddingLeft: "1.2rem" }}>
              {(activeArea.top_issues && activeArea.top_issues.length > 0
                ? activeArea.top_issues
                : [activeArea.top_issue]
              ).map((issue) => (
                <li key={issue}>{issue}</li>
              ))}
            </ul>
          </div>
        </section>
      )}

      <section className="card" aria-label="Actions being taken in your area">
        <h2 style={{ marginTop: 0 }}>
          {lang === "hi" ? "आपके क्षेत्र में क्या कदम उठाए गए हैं" : "Preventive Action Status in Your Area"}
        </h2>
        {matchingActions.length === 0 ? (
          <p className="muted-text" style={{ marginBottom: 0 }}>
            {lang === "hi"
              ? "इस ब्लॉक के लिए वर्तमान में कोई लंबित क्लस्टर कार्य योजना दर्ज नहीं है — नियमित हेल्पलाइन ट्रैकिंग जारी है।"
              : "No escalated cluster action plan is active for this specific block; routine CM Helpline 181 tracking continues."}
          </p>
        ) : (
          matchingActions.map((act, idx) => (
            <div
              key={`${act.department}-${idx}`}
              className="card"
              style={{ background: "#0b0f19", marginBottom: "0.6rem" }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
                <strong>
                  {act.department} — {act.block_ward}
                </strong>
                <span className="pill badge-low">
                  {lang === "hi" ? "स्थिति:" : "Status:"} {act.action_status}
                </span>
              </div>
              <p style={{ margin: "0.4rem 0 0" }}>{act.recommended_action}</p>
            </div>
          ))
        )}
      </section>

      <footer
        role="contentinfo"
        className="card"
        style={{
          marginBottom: 0,
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          gap: "0.5rem",
          fontSize: "0.8rem",
        }}
      >
        <span>
          <strong>Demo data - synthetic</strong> | Public aggregated citizen status only (zero PII, no officer controls)
        </span>
        <span className="muted-text">
          <Link href="/statistics">Statistics</Link> &middot; <Link href="/scorecard">Scorecard</Link>
        </span>
      </footer>
    </main>
  );
}
