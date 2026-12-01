"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useState } from "react";
import type { Lang, SnapshotData } from "@/lib/types";

const StatsChoroplethMap = dynamic(() => import("@/components/StatsChoroplethMap"), {
  ssr: false,
  loading: () => (
    <div className="card" style={{ height: "340px", display: "flex", alignItems: "center", justifyContent: "center" }}>
      Loading MP District Statistics Map...
    </div>
  ),
});

const DONUT_COLORS = ["#e11d48", "#e69f00", "#56b4e9", "#009e73", "#a78bfa", "#f472b6", "#facc15"];

export function StatisticsClient({ snapshot }: { snapshot: SnapshotData }) {
  const [lang, setLang] = useState<Lang>("en");

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const ov = snapshot.overview;
  const depts = snapshot.resolution_quality["30"].by_department;
  const districts = snapshot.district_stats ?? [];
  const topDistricts = [...districts].sort((a, b) => b.repeat_rate - a.repeat_rate).slice(0, 10);
  const monthly = snapshot.statistics_summary?.monthly_trend ?? [];
  const categories = snapshot.statistics_summary?.category_breakdown ?? [];

  const maxDeptRep = Math.max(0.1, ...depts.map((d) => d.repeat_rate));
  const maxDistRep = Math.max(0.1, ...topDistricts.map((d) => d.repeat_rate));
  const maxSlaDays = Math.max(1, ...depts.flatMap((d) => [d.median_close_days, d.sla_target_days]));

  const maxMonCount = Math.max(1, ...monthly.map((m) => m.count));
  const mStepX = monthly.length > 1 ? 560 / (monthly.length - 1) : 0;
  const monthlyLinePoints = monthly
    .map((m, i) => {
      const x = 40 + i * mStepX;
      const y = 175 - (m.count / maxMonCount) * 140;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  const totalCat = Math.max(1, categories.reduce((acc, c) => acc + c.count, 0));
  const radius = 56;
  const circumference = 2 * Math.PI * radius;
  let cumOffset = 0;

  return (
    <main id="main-content" className="main-area" style={{ maxWidth: "1180px", margin: "0 auto" }}>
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
          <h1 style={{ margin: 0, fontSize: "1.6rem" }}>
            {lang === "hi"
              ? "नागरीलेंस म.प्र. — शिकायत सांख्यिकी और रुझान"
              : "Nagrilens MP — Grievance Statistics & Analytics"}
          </h1>
          <p className="muted-text" style={{ margin: "0.2rem 0 0" }}>
            {lang === "hi"
              ? "पूर्व-गणित सिंथेटिक डेटा से प्राप्त राज्य-स्तरीय विभागीय, ज़िला और मासिक आँकड़े।"
              : "Precomputed state-wide department, district, SLA, and monthly metrics from synthetic snapshot.json."}
          </p>
        </div>
        <div className="btn-row" role="group" aria-label="Language and page links">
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
          <Link href="/" className="btn" style={{ textDecoration: "none" }}>
            {lang === "hi" ? "डैशबोर्ड" : "Dashboard"}
          </Link>
          <Link href="/scorecard" className="btn" style={{ textDecoration: "none" }}>
            {lang === "hi" ? "स्कोरकार्ड" : "Scorecard"}
          </Link>
          <Link href="/login" className="btn btn-primary" style={{ textDecoration: "none" }}>
            {lang === "hi" ? "लॉगिन" : "Role Login"}
          </Link>
        </div>
      </header>

      <section className="kpi-grid" aria-label="Statewide statistics KPIs">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">{lang === "hi" ? "कुल शिकायतें" : "Total Grievances"}</div>
          <div className="kpi-val">{ov.total_grievances.toLocaleString()}</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">{lang === "hi" ? "दोहराव दर" : "Repeat Rate"}</div>
          <div className="kpi-val">{(ov.overall_repeat_rate * 100).toFixed(1)}%</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">{lang === "hi" ? "पुनः खुलने की दर" : "Reopen Rate"}</div>
          <div className="kpi-val">{(ov.overall_reopen_rate * 100).toFixed(1)}%</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">{lang === "hi" ? "औसत बंद करने का समय" : "Avg Time-to-Close"}</div>
          <div className="kpi-val">{ov.avg_close_days}d</div>
          <div className="kpi-delta">SLA Target: {ov.sla_target_days}d</div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted-text">{lang === "hi" ? "सक्रिय अलर्ट" : "Active Alerts"}</div>
          <div className="kpi-val">{ov.alerts_count}</div>
        </div>
      </section>

      <StatsChoroplethMap districtStats={districts} lang={lang} />

      <div className="grid-2">
        <section className="card" aria-label="Department repeat rate bar chart">
          <h2 style={{ marginTop: 0 }}>
            {lang === "hi" ? "विभाग-वार दोहराव दर" : "1. Department-wise Repeat Rate"}
          </h2>
          <svg
            viewBox="0 0 560 220"
            style={{ width: "100%", height: "210px", background: "#0b0f19", borderRadius: "8px", border: "1px solid #2c3b59" }}
            role="img"
            aria-label="Horizontal bar chart of repeat complaint rate by department"
          >
            {depts.map((d, i) => {
              const y = 16 + i * 28;
              const barW = Math.max(8, (d.repeat_rate / maxDeptRep) * 290);
              return (
                <g key={d.group_key}>
                  <text x={8} y={y + 14} fill="#e2e8f0" fontSize="11">
                    {d.group_key.slice(0, 20)}
                  </text>
                  <rect x={165} y={y + 2} width={barW} height={16} rx={3} fill="#e69f00" />
                  <text x={170 + barW} y={y + 14} fill="#fef3c7" fontSize="11">
                    {(d.repeat_rate * 100).toFixed(1)}%
                  </text>
                </g>
              );
            })}
          </svg>
          <details style={{ marginTop: "0.55rem" }}>
            <summary style={{ cursor: "pointer" }}>Accessible Data Table (Departments)</summary>
            <div className="table-wrap" style={{ maxHeight: "200px", marginTop: "0.4rem" }}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Department</th>
                    <th scope="col">Total</th>
                    <th scope="col">Repeat %</th>
                    <th scope="col">Reopen %</th>
                  </tr>
                </thead>
                <tbody>
                  {depts.map((d) => (
                    <tr key={d.group_key}>
                      <td>{d.group_key}</td>
                      <td>{d.total_count.toLocaleString()}</td>
                      <td>{(d.repeat_rate * 100).toFixed(1)}%</td>
                      <td>{(d.reopen_rate * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </section>

        <section className="card" aria-label="District repeat rate ranking bar chart">
          <h2 style={{ marginTop: 0 }}>
            {lang === "hi" ? "ज़िला-वार रैंकिंग (शीर्ष 10)" : "2. District-wise Repeat Ranking (Top 10)"}
          </h2>
          <svg
            viewBox="0 0 560 220"
            style={{ width: "100%", height: "210px", background: "#0b0f19", borderRadius: "8px", border: "1px solid #2c3b59" }}
            role="img"
            aria-label="Bar chart ranking top 10 districts by repeat rate"
          >
            {topDistricts.map((d, i) => {
              const y = 10 + i * 20;
              const barW = Math.max(8, (d.repeat_rate / maxDistRep) * 320);
              return (
                <g key={d.district}>
                  <text x={8} y={y + 12} fill="#e2e8f0" fontSize="11">
                    {i + 1}. {d.district}
                  </text>
                  <rect x={140} y={y + 2} width={barW} height={13} rx={3} fill="#56b4e9" />
                  <text x={146 + barW} y={y + 12} fill="#e0f2fe" fontSize="11">
                    {(d.repeat_rate * 100).toFixed(1)}% ({d.grievance_count})
                  </text>
                </g>
              );
            })}
          </svg>
          <details style={{ marginTop: "0.55rem" }}>
            <summary style={{ cursor: "pointer" }}>Accessible Data Table (All {districts.length} Districts)</summary>
            <div className="table-wrap" style={{ maxHeight: "200px", marginTop: "0.4rem" }}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">District</th>
                    <th scope="col">Count</th>
                    <th scope="col">Repeat %</th>
                    <th scope="col">Reopen %</th>
                    <th scope="col">Per Lakh</th>
                    <th scope="col">Avg Close</th>
                  </tr>
                </thead>
                <tbody>
                  {districts.map((d) => (
                    <tr key={d.district}>
                      <td>{d.district}</td>
                      <td>{d.grievance_count.toLocaleString()}</td>
                      <td>{(d.repeat_rate * 100).toFixed(1)}%</td>
                      <td>{(d.reopen_rate * 100).toFixed(1)}%</td>
                      <td>{d.complaints_per_lakh}</td>
                      <td>{d.avg_close_days}d</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </section>
      </div>

      <div className="grid-2">
        <section className="card" aria-label="Monthly complaint trend line chart">
          <h2 style={{ marginTop: 0 }}>
            {lang === "hi" ? "मासिक शिकायत रुझान" : "3. Monthly Volume Trend"}
          </h2>
          <svg
            viewBox="0 0 640 210"
            style={{ width: "100%", height: "200px", background: "#0b0f19", borderRadius: "8px", border: "1px solid #2c3b59" }}
            role="img"
            aria-label="Monthly synthetic grievance volume line chart"
          >
            <line x1={40} y1={175} x2={600} y2={175} stroke="#334155" strokeWidth="1" />
            {monthly.length > 0 && (
              <polyline fill="none" stroke="#34d399" strokeWidth="3" points={monthlyLinePoints} />
            )}
            {monthly.map((m, i) => {
              const x = 40 + i * mStepX;
              const y = 175 - (m.count / maxMonCount) * 140;
              return (
                <g key={m.month}>
                  <circle cx={x} cy={y} r={4} fill="#6ee7b7" />
                  <text x={x - 16} y={194} fill="#cbd5e1" fontSize="10">
                    {m.month}
                  </text>
                </g>
              );
            })}
          </svg>
          <details style={{ marginTop: "0.55rem" }}>
            <summary style={{ cursor: "pointer" }}>Accessible Data Table (Monthly Trend)</summary>
            <div className="table-wrap" style={{ maxHeight: "180px", marginTop: "0.4rem" }}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Month</th>
                    <th scope="col">Total</th>
                    <th scope="col">Repeats</th>
                    <th scope="col">Repeat %</th>
                  </tr>
                </thead>
                <tbody>
                  {monthly.map((m) => (
                    <tr key={m.month}>
                      <td>{m.month}</td>
                      <td>{m.count.toLocaleString()}</td>
                      <td>{m.repeat_count.toLocaleString()}</td>
                      <td>{(m.repeat_rate * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </section>

        <section className="card" aria-label="Category breakdown donut chart">
          <h2 style={{ marginTop: 0 }}>
            {lang === "hi" ? "श्रेणी-वार शिकायत वितरण" : "4. Category-wise Breakdown"}
          </h2>
          <div style={{ display: "flex", gap: "1rem", alignItems: "center", flexWrap: "wrap" }}>
            <svg
              viewBox="0 0 160 160"
              style={{ width: "160px", height: "160px", flexShrink: 0 }}
              role="img"
              aria-label="Donut chart of grievance categories"
            >
              {categories.slice(0, 7).map((c, idx) => {
                const frac = c.count / totalCat;
                const dash = frac * circumference;
                const el = (
                  <circle
                    key={c.category}
                    cx="80"
                    cy="80"
                    r={radius}
                    fill="transparent"
                    stroke={DONUT_COLORS[idx % DONUT_COLORS.length]}
                    strokeWidth="22"
                    strokeDasharray={`${dash} ${circumference - dash}`}
                    strokeDashoffset={-cumOffset}
                    transform="rotate(-90 80 80)"
                  />
                );
                cumOffset += dash;
                return el;
              })}
              <text x="80" y="84" textAnchor="middle" fill="#f8fafc" fontSize="13" fontWeight="700">
                {categories.length} Cats
              </text>
            </svg>
            <ul style={{ listStyle: "none", margin: 0, padding: 0, fontSize: "0.82rem", flex: 1 }}>
              {categories.slice(0, 7).map((c, idx) => (
                <li key={c.category} style={{ marginBottom: "0.25rem", display: "flex", alignItems: "center", gap: "0.4rem" }}>
                  <span
                    style={{
                      width: "10px",
                      height: "10px",
                      borderRadius: "2px",
                      background: DONUT_COLORS[idx % DONUT_COLORS.length],
                      display: "inline-block",
                    }}
                  />
                  <span>
                    {c.category}: <strong>{c.share_pct}%</strong>
                  </span>
                </li>
              ))}
            </ul>
          </div>
          <details style={{ marginTop: "0.55rem" }}>
            <summary style={{ cursor: "pointer" }}>Accessible Data Table (All Categories)</summary>
            <div className="table-wrap" style={{ maxHeight: "180px", marginTop: "0.4rem" }}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Category</th>
                    <th scope="col">Count</th>
                    <th scope="col">Share</th>
                    <th scope="col">Repeat %</th>
                  </tr>
                </thead>
                <tbody>
                  {categories.map((c) => (
                    <tr key={c.category}>
                      <td>{c.category}</td>
                      <td>{c.count.toLocaleString()}</td>
                      <td>{c.share_pct}%</td>
                      <td>{(c.repeat_rate * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </section>
      </div>

      <section className="card" aria-label="Resolution time versus service standard">
        <h2 style={{ marginTop: 0 }}>
          {lang === "hi"
            ? "5. समाधान समय बनाम सेवा मानक (SLA)"
            : "5. Median Resolution Time vs Service Standard (SLA)"}
        </h2>
        <svg
          viewBox="0 0 720 220"
          style={{ width: "100%", height: "210px", background: "#0b0f19", borderRadius: "8px", border: "1px solid #2c3b59" }}
          role="img"
          aria-label="Comparison of median close days against SLA target days by department"
        >
          {depts.map((d, i) => {
            const y = 16 + i * 28;
            const medW = Math.max(8, (d.median_close_days / maxSlaDays) * 340);
            const slaW = Math.max(8, (d.sla_target_days / maxSlaDays) * 340);
            return (
              <g key={d.group_key}>
                <text x={8} y={y + 13} fill="#e2e8f0" fontSize="11">
                  {d.group_key.slice(0, 22)}
                </text>
                <rect x={175} y={y + 1} width={medW} height={9} rx={2} fill="#60a5fa" />
                <rect x={175} y={y + 12} width={slaW} height={7} rx={2} fill="#34d399" opacity={0.8} />
                <text x={530} y={y + 13} fill="#cbd5e1" fontSize="11">
                  Median {d.median_close_days}d vs SLA {d.sla_target_days}d (Breach {(d.sla_breach_rate * 100).toFixed(0)}%)
                </text>
              </g>
            );
          })}
        </svg>
        <div className="table-wrap" style={{ maxHeight: "240px", marginTop: "0.65rem" }}>
          <table>
            <thead>
              <tr>
                <th scope="col">Department</th>
                <th scope="col">Median Close (Days)</th>
                <th scope="col">P90 Close (Days)</th>
                <th scope="col">SLA Standard (Days)</th>
                <th scope="col">SLA Breach Rate</th>
              </tr>
            </thead>
            <tbody>
              {depts.map((d) => (
                <tr key={d.group_key}>
                  <td>{d.group_key}</td>
                  <td>{d.median_close_days}</td>
                  <td>{d.p90_close_days}</td>
                  <td>{d.sla_target_days}</td>
                  <td>{(d.sla_breach_rate * 100).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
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
          <strong>Demo data - synthetic</strong> | Precomputed from snapshot.json (zero PII)
        </span>
        <span className="muted-text">
          <Link href="/">Dashboard</Link> &middot; <Link href="/scorecard">Scorecard</Link> &middot;{" "}
          <Link href="/login">Login</Link>
        </span>
      </footer>
    </main>
  );
}
