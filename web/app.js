const I18N = {
  en: {
    subtitle: "CM Helpline 181 Root-Cause Intelligence",
    shadow: "SHADOW MODE: System only recommends, no automated action. Aggregated locations only.",
    synth: "Demo data - synthetic (20,000 de-identified records)",
    tabs: [
      ["overview", "🗺️ Overview & MP Map"],
      ["hotspots", "🔥 Hotspots"],
      ["clusters", "🧬 Root-Cause Clusters"],
      ["alerts", "🚨 Alerts & Forecast"],
      ["interventions", "🛠️ Interventions"],
      ["impact", "📉 Impact (DiD)"],
      ["quality", "⏱️ Resolution Quality"],
      ["governance", "🛡️ Governance & Audit"],
    ],
    kpi: ["Total Grievances", "Repeat Rate", "Reopen Rate", "Avg Close vs SLA", "Active Alerts", "Actions Closed %"],
    humanReview: "Human review required",
    rc: {
      infrastructure_fault: "Infrastructure Fault",
      closure_without_resolution: "Closure Without Resolution",
      resource_gap: "Resource / Staffing Gap",
      process_failure: "Process / Portal Failure",
      coordination_gap: "Inter-Dept Coordination Gap",
    },
  },
  hi: {
    subtitle: "सीएम हेल्पलाइन 181 मूल-कारण इंटेलिजेंस",
    shadow: "शैडो मोड सक्रिय: सिस्टम केवल सुझाव देता है, कोई स्वचालित कार्रवाई नहीं। केवल ब्लॉक/वार्ड डेटा।",
    synth: "डेमो डेटा - सिंथेटिक (20,000 अनाम शिकायतें)",
    tabs: [
      ["overview", "🗺️ सारांश एवं म.प्र. मानचित्र"],
      ["hotspots", "🔥 हॉटस्पॉट"],
      ["clusters", "🧬 मूल-कारण क्लस्टर"],
      ["alerts", "🚨 अलर्ट व पूर्वानुमान"],
      ["interventions", "🛠️ सुधारात्मक हस्तक्षेप"],
      ["impact", "📉 प्रभाव (DiD)"],
      ["quality", "⏱️ निराकरण गुणवत्ता"],
      ["governance", "🛡️ शासन एवं ऑडिट"],
    ],
    kpi: ["कुल शिकायतें", "दोहराव दर", "पुनः खुलने की दर", "औसत निराकरण बनाम SLA", "सक्रिय अलर्ट", "पूर्ण कार्रवाई %"],
    humanReview: "मानव समीक्षा आवश्यक",
    rc: {
      infrastructure_fault: "बुनियादी ढांचा खराबी",
      closure_without_resolution: "बिना समाधान बंद (फर्जी क्लोजर)",
      resource_gap: "संसाधन / स्टाफ की कमी",
      process_failure: "प्रक्रिया / पोर्टल त्रुटि",
      coordination_gap: "अंतर-विभागीय समन्वय कमी",
    },
  },
};

const state = {
  data: null,
  geojson: null,
  lang: "en",
  tab: "overview",
  role: "State Admin",
  roleSub: "",
  search: { district: null, department: null, category: null, keywords: [], tags: [] },
  mapMetric: "repeat_rate",
  mapPeriod: "ALL",
  drillDistrict: null,
  selectedClusterId: null,
  selectedIvId: null,
  rqWindow: "14",
};

const DEPT_ALIASES = {
  phed: "PHED", water: "PHED", paani: "PHED", handpump: "PHED", pipeline: "PHED",
  energy: "Energy (DISCOM)", discom: "Energy (DISCOM)", electricity: "Energy (DISCOM)", power: "Energy (DISCOM)", bijli: "Energy (DISCOM)", transformer: "Energy (DISCOM)",
  urban: "Urban Development", drain: "Urban Development", nali: "Urban Development", garbage: "Urban Development",
  food: "Food & Civil Supplies", ration: "Food & Civil Supplies", ekyc: "Food & Civil Supplies",
  revenue: "Revenue", namantaran: "Revenue", pwd: "PWD", road: "PWD", health: "Health", doctor: "Health",
};

function parseQuery(raw) {
  const low = (raw || "").trim().toLowerCase();
  if (!low) return { district: null, department: null, category: null, keywords: [], tags: [] };
  const districts = [...new Set(state.data.geospatial.map((g) => g.district))];
  let district = null;
  let department = null;
  const tags = [];
  for (const d of districts) {
    if (new RegExp(`\\b${d.toLowerCase()}\\b`).test(low)) { district = d; tags.push(`District: ${d}`); break; }
  }
  for (const [k, v] of Object.entries(DEPT_ALIASES)) {
    if (new RegExp(`\\b${k}\\b`).test(low)) { department = v; tags.push(`Dept: ${v}`); break; }
  }
  const stop = new Set(["complaints", "complaint", "repeat", "in", "for", "of", "the", "last", "days"]);
  const kws = low.split(/\s+/).filter((w) => w.length > 2 && !stop.has(w) && w !== (district || "").toLowerCase());
  return { district, department, category: null, keywords: kws, tags };
}

function activeFilters() {
  return {
    district: (state.role === "District Officer" ? state.roleSub : null) || state.search.district,
    department: (state.role === "Department Officer" ? state.roleSub : null) || state.search.department,
  };
}

function filterRows(rows) {
  const f = activeFilters();
  return rows.filter((r) => (!f.district || r.district === f.district) && (!f.department || r.department === f.department));
}

function badge(tier) {
  const cls = tier === "High" ? "badge-high" : tier === "Medium" ? "badge-medium" : "badge-low";
  return `<span class="pill ${cls}">${tier}</span>`;
}

function pct(v) { return `${(Number(v || 0) * 100).toFixed(1)}%`; }

function renderTabs() {
  const L = I18N[state.lang];
  document.getElementById("sidebarSubtitle").textContent = L.subtitle;
  document.getElementById("bannerShadow").textContent = "🛡️ " + L.shadow;
  document.getElementById("bannerSynth").textContent = "🧪 " + L.synth;
  const el = document.getElementById("navTabs");
  el.innerHTML = L.tabs.map(([id, label]) =>
    `<button class="tab-btn ${state.tab === id ? "active" : ""}" data-tab="${id}">${label}</button>`
  ).join("");
  el.querySelectorAll("button").forEach((b) => {
    b.onclick = () => { state.tab = b.dataset.tab; render(); };
  });
}

function renderOverview(container) {
  const L = I18N[state.lang];
  const ov = state.data.overview;
  const gRows = filterRows(state.data.geospatial);
  const totalG = gRows.reduce((s, r) => s + r.grievance_count, 0);
  const repRate = totalG ? gRows.reduce((s, r) => s + r.repeat_rate * r.grievance_count, 0) / totalG : 0;
  const reoRate = totalG ? gRows.reduce((s, r) => s + r.reopen_rate * r.grievance_count, 0) / totalG : 0;
  const alertsN = filterRows(state.data.alerts).length;
  const ivs = filterRows(state.data.interventions);
  const acc = ivs.filter((x) => x.officer_decision === "accepted" || x.officer_decision === "edited").length;
  const cls = ivs.filter((x) => x.action_status === "closed").length;
  const d = ov.deltas || {};

  container.innerHTML = `
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">${L.kpi[0]}</div><div class="kpi-val">${totalG.toLocaleString()}</div><div class="kpi-delta">${d.grievances_pct !== undefined ? `${d.grievances_pct > 0 ? "+" : ""}${d.grievances_pct}% vs 30d` : ""}</div></div>
      <div class="card"><div class="kpi-label">${L.kpi[1]}</div><div class="kpi-val">${pct(repRate)}</div><div class="kpi-delta">${d.repeat_rate_pp !== undefined ? `${d.repeat_rate_pp > 0 ? "+" : ""}${d.repeat_rate_pp} pp` : ""}</div></div>
      <div class="card"><div class="kpi-label">${L.kpi[2]}</div><div class="kpi-val">${pct(reoRate)}</div><div class="kpi-delta">${d.reopen_rate_pp !== undefined ? `${d.reopen_rate_pp > 0 ? "+" : ""}${d.reopen_rate_pp} pp` : ""}</div></div>
      <div class="card"><div class="kpi-label">${L.kpi[3]}</div><div class="kpi-val">${ov.avg_close_days}d / ${ov.sla_target_days}d</div><div class="kpi-delta">${d.avg_close_diff !== undefined ? `${d.avg_close_diff > 0 ? "+" : ""}${d.avg_close_diff}d` : ""}</div></div>
      <div class="card"><div class="kpi-label">${L.kpi[4]}</div><div class="kpi-val">${alertsN}</div><div class="kpi-delta">${d.alerts_diff !== undefined ? `${d.alerts_diff > 0 ? "+" : ""}${d.alerts_diff} vs 30d` : ""}</div></div>
      <div class="card"><div class="kpi-label">${L.kpi[5]}</div><div class="kpi-val">${acc ? Math.round((cls / acc) * 100) : 0}%</div><div class="kpi-delta">${cls}/${acc} closed</div></div>
    </div>

    <div class="card">
      <div class="controls-row">
        <div>
          <label>Map Metric</label>
          <select id="mapMetricSel">
            <option value="repeat_rate" ${state.mapMetric === "repeat_rate" ? "selected" : ""}>Repeat Rate</option>
            <option value="reopen_rate" ${state.mapMetric === "reopen_rate" ? "selected" : ""}>Reopen Rate</option>
            <option value="grievance_count" ${state.mapMetric === "grievance_count" ? "selected" : ""}>Grievance Volume</option>
            <option value="alert_count" ${state.mapMetric === "alert_count" ? "selected" : ""}>Emerging Alerts</option>
          </select>
        </div>
        <div>
          <label>Time Period (Trend Animation)</label>
          <select id="mapPeriodSel"></select>
        </div>
        <div>
          <label>District Drill-Down</label>
          <select id="drillDistSel"></select>
        </div>
      </div>
      <div id="mpMapDiv" style="height:490px;"></div>
      <div id="drillTableDiv" style="margin-top:0.8rem;"></div>
    </div>
  `;

  const periods = ["ALL", ...new Set(state.data.geospatial_timeseries.map((x) => x.period))].sort();
  const pSel = document.getElementById("mapPeriodSel");
  pSel.innerHTML = periods.map((p) => `<option value="${p}" ${state.mapPeriod === p ? "selected" : ""}>${p === "ALL" ? "All Periods (Jun–Nov 2026)" : p}</option>`).join("");
  pSel.onchange = (e) => { state.mapPeriod = e.target.value; drawMap(); };
  document.getElementById("mapMetricSel").onchange = (e) => { state.mapMetric = e.target.value; drawMap(); };

  const dists = ["", ...new Set(gRows.map((x) => x.district))].sort();
  const dSel = document.getElementById("drillDistSel");
  dSel.innerHTML = dists.map((d) => `<option value="${d}" ${state.drillDistrict === d ? "selected" : ""}>${d || "All Districts (Click map or choose)"}</option>`).join("");
  dSel.onchange = (e) => { state.drillDistrict = e.target.value || null; renderDrillTable(); };

  function currentGeoRows() {
    const src = state.mapPeriod === "ALL"
      ? state.data.geospatial
      : state.data.geospatial_timeseries.filter((x) => x.period === state.mapPeriod);
    return filterRows(src);
  }

  function renderDrillTable() {
    const rows = currentGeoRows().filter((r) => !state.drillDistrict || r.district === state.drillDistrict);
    rows.sort((a, b) => b[state.mapMetric] - a[state.mapMetric]);
    document.getElementById("drillTableDiv").innerHTML = `
      <div style="font-weight:600; margin-bottom:0.4rem;">Block/Ward Breakdown ${state.drillDistrict ? `— ${state.drillDistrict}` : "(Top 15 MP Hotspots)"}</div>
      <div class="table-wrap" style="max-height:260px;">
        <table><thead><tr><th>District</th><th>Block / Ward</th><th>Count</th><th>Repeat</th><th>Reopen</th><th>Alerts</th><th>Top Dept</th><th>Top Issue</th></tr></thead>
        <tbody>${rows.slice(0, 15).map((r) => `<tr><td>${r.district}</td><td>${r.block_ward}</td><td>${r.grievance_count}</td><td>${pct(r.repeat_rate)}</td><td>${pct(r.reopen_rate)}</td><td>${r.alert_count}</td><td>${r.top_department}</td><td>${r.top_issue}</td></tr>`).join("")}</tbody></table>
      </div>`;
  }

  function drawMap() {
    const rows = currentGeoRows();
    const metric = state.mapMetric;
    const isRate = metric === "repeat_rate" || metric === "reopen_rate";
    const byDist = {};
    rows.forEach((r) => {
      if (!byDist[r.district]) byDist[r.district] = { sum: 0, n: 0, cnt: 0 };
      byDist[r.district].sum += r[metric];
      byDist[r.district].n += 1;
      byDist[r.district].cnt += r.grievance_count;
    });
    const allGeoDists = state.geojson.features.map((f) => f.properties.district);
    const zVals = allGeoDists.map((d) => {
      const rec = byDist[d];
      if (!rec) return 0;
      return isRate ? rec.sum / rec.n : rec.sum;
    });

    const maxCnt = Math.max(1, ...rows.map((r) => r.grievance_count));
    const traces = [
      {
        type: "choroplethmapbox",
        geojson: state.geojson,
        locations: allGeoDists,
        featureidkey: "properties.district",
        z: zVals,
        colorscale: metric === "grievance_count" ? "Blues" : "YlOrRd",
        marker: { opacity: 0.45, line: { width: 1, color: "#475569" } },
        colorbar: { title: metric, thickness: 12, tickformat: isRate ? ".0%" : "," },
      },
      {
        type: "scattermapbox",
        lat: rows.map((r) => r.lat),
        lon: rows.map((r) => r.lon),
        mode: "markers",
        marker: {
          size: rows.map((r) => (r.grievance_count / maxCnt) * 22 + 7),
          color: rows.map((r) => r[metric]),
          colorscale: metric === "grievance_count" ? "Blues" : "YlOrRd",
          opacity: 0.92,
        },
        customdata: rows.map((r) => [r.district, r.block_ward, r.grievance_count, isRate ? pct(r[metric]) : r[metric], r.top_department, r.top_issue]),
        hovertemplate: "<b>%{customdata[1]}</b> (%{customdata[0]})<br>Grievances: %{customdata[2]}<br>Metric: %{customdata[3]}<br>Dept: %{customdata[4]}<br>Issue: %{customdata[5]}<extra></extra>",
      },
    ];

    Plotly.newPlot("mpMapDiv", traces, {
      mapbox: { style: "carto-darkmatter", center: { lat: 23.5, lon: 78.5 }, zoom: 5.5, bounds: { west: 73.5, east: 83.2, south: 20.6, north: 27.1 } },
      margin: { l: 0, r: 0, t: 0, b: 0 },
      paper_bgcolor: "#131a2a",
      font: { color: "#e5e7eb" },
      showlegend: false,
    }, { responsive: true });

    const mapEl = document.getElementById("mpMapDiv");
    mapEl.on("plotly_click", (ev) => {
      const pt = ev.points && ev.points[0];
      if (!pt) return;
      const dist = pt.location || (pt.customdata && pt.customdata[0]);
      if (dist) { state.drillDistrict = dist; dSel.value = dist; renderDrillTable(); }
    });
    renderDrillTable();
  }

  drawMap();
}

function renderHotspots(container) {
  let rows = filterRows(state.data.hotspots);
  const dists = ["All", ...new Set(rows.map((r) => r.district))].sort();
  const depts = ["All", ...new Set(rows.map((r) => r.department))].sort();

  container.innerHTML = `
    <div class="card">
      <div class="controls-row">
        <div><label>District</label><select id="hsDist">${dists.map((x) => `<option>${x}</option>`).join("")}</select></div>
        <div><label>Department</label><select id="hsDept">${depts.map((x) => `<option>${x}</option>`).join("")}</select></div>
        <div><label>Priority Tier</label><select id="hsTier"><option>All</option><option>High</option><option>Medium</option><option>Low</option></select></div>
        <div style="display:flex; align-items:flex-end;"><button class="btn btn-primary" id="btnCsv">Download CSV</button></div>
      </div>
      <div id="hsTable"></div>
    </div>
  `;

  function update() {
    const d = document.getElementById("hsDist").value;
    const dp = document.getElementById("hsDept").value;
    const tr = document.getElementById("hsTier").value;
    const out = rows.filter((r) => (d === "All" || r.district === d) && (dp === "All" || r.department === dp) && (tr === "All" || r.priority_tier === tr));
    document.getElementById("hsTable").innerHTML = `
      <div class="table-wrap"><table><thead><tr><th>Tier</th><th>Score</th><th>District</th><th>Block / Ward</th><th>Department</th><th>Category</th><th>Count</th><th>Repeat</th><th>Reopen</th><th>SLA Breach</th></tr></thead>
      <tbody>${out.map((r) => `<tr><td>${badge(r.priority_tier)}</td><td><b>${r.priority_score}</b></td><td>${r.district}</td><td>${r.block_ward}</td><td>${r.department}</td><td>${r.category}</td><td>${r.grievance_count}</td><td>${pct(r.repeat_rate)}</td><td>${pct(r.reopen_rate)}</td><td>${pct(r.sla_breach_rate)}</td></tr>`).join("")}</tbody></table></div>`;
    document.getElementById("btnCsv").onclick = () => {
      const hdr = "priority_tier,priority_score,district,block_ward,department,category,grievance_count,repeat_rate,reopen_rate,sla_breach_rate\n";
      const body = out.map((r) => `${r.priority_tier},${r.priority_score},"${r.district}","${r.block_ward}","${r.department}","${r.category}",${r.grievance_count},${r.repeat_rate},${r.reopen_rate},${r.sla_breach_rate}`).join("\n");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([hdr + body], { type: "text/csv" }));
      a.download = "nagrilens_hotspots.csv";
      a.click();
    };
  }
  ["hsDist", "hsDept", "hsTier"].forEach((id) => (document.getElementById(id).onchange = update));
  update();
}

function renderClusters(container) {
  const L = I18N[state.lang];
  let rows = filterRows(state.data.clusters);
  if (state.search.keywords.length) {
    const matched = rows.filter((r) => state.search.keywords.some((kw) => (`${r.district} ${r.block_ward} ${r.department} ${r.top_terms.join(" ")}`).toLowerCase().includes(kw)));
    if (matched.length) rows = matched;
  }
  if (!rows.length) { container.innerHTML = `<div class="card">No clusters match filters.</div>`; return; }
  if (!state.selectedClusterId || !rows.some((r) => r.id === state.selectedClusterId)) state.selectedClusterId = rows[0].id;
  const cl = rows.find((r) => r.id === state.selectedClusterId);

  container.innerHTML = `
    <div class="card">
      <label>Select Root-Cause Cluster</label>
      <select id="clSel">${rows.map((c) => `<option value="${c.id}" ${c.id === cl.id ? "selected" : ""}>${c.id} — ${c.district} / ${c.block_ward} (${L.rc[c.root_cause_type] || c.root_cause_type}, ${pct(c.repeat_rate)} repeat)</option>`).join("")}</select>
    </div>
    <div class="card">
      <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
        <div><strong>${cl.id}</strong> — ${cl.block_ward}, ${cl.district} (${cl.department})</div>
        <div>${badge(cl.repeat_rate >= 0.45 ? "High" : "Medium")} <span class="pill pill-review">🧑‍⚖️ ${L.humanReview}</span> <span class="pill pill-shadow">Confidence: ${cl.root_cause_confidence}</span></div>
      </div>
      <p>${state.lang === "hi" ? `${cl.district} के ${cl.block_ward} (${cl.department}) में ${cl.grievance_count} शिकायतें। संभावित मूल कारण: <b>${L.rc[cl.root_cause_type] || cl.root_cause_type}</b>।` : `Cluster of <b>${cl.grievance_count} complaints</b> in ${cl.block_ward}, ${cl.district} (${cl.department}). Likely root cause: <b>${L.rc[cl.root_cause_type] || cl.root_cause_type}</b>.`}</p>
      <div class="sub">${cl.root_cause_reasoning}</div>
      <div style="margin:0.6rem 0;"><strong>Top Terms:</strong> ${cl.top_terms.map((t) => `<code>${t}</code>`).join(" · ")}</div>
      <div id="clSpark" style="height:220px;"></div>
      <div style="margin-top:0.6rem;"><strong>3 Redacted Sample Complaints (Zero PII):</strong>${cl.example_redacted_texts.slice(0, 3).map((x, i) => `<div class="sample-box">[${i + 1}] ${x}</div>`).join("")}</div>
    </div>
  `;
  document.getElementById("clSel").onchange = (e) => { state.selectedClusterId = e.target.value; renderClusters(container); };
  const tr = cl.weekly_trend || [];
  Plotly.newPlot("clSpark", [
    { x: tr.map((w) => w.week_start), y: tr.map((w) => w.count), name: "Total", type: "scatter", fill: "tozeroy" },
    { x: tr.map((w) => w.week_start), y: tr.map((w) => w.repeat_count), name: "Repeat", type: "scatter", fill: "tozeroy" },
  ], { margin: { l: 35, r: 10, t: 10, b: 30 }, paper_bgcolor: "#131a2a", plot_bgcolor: "#131a2a", font: { color: "#e5e7eb" } });
}

function renderAlerts(container) {
  const alerts = filterRows(state.data.alerts);
  const fc = filterRows(state.data.forecast);
  container.innerHTML = `
    <div class="card">
      <h3>Emerging-Issue Alerts & Time-to-Detect</h3>
      <div class="table-wrap" style="max-height:290px;"><table><thead><tr><th>Severity</th><th>Dept</th><th>District / Block</th><th>Onset</th><th>Detected</th><th>TTD (Days)</th><th>Baseline → Obs</th><th>Z-Score</th></tr></thead>
      <tbody>${alerts.map((a) => `<tr><td>${badge(a.severity === "critical" ? "High" : "Medium")}</td><td>${a.department}</td><td>${a.district} / ${a.block_ward}</td><td>${(a.pattern_start_date || "").slice(0, 10)}</td><td>${a.alert_date.slice(0, 10)}</td><td><b>${a.time_to_detect_days ?? "-"}</b></td><td>${a.baseline_count} → <b>${a.observed_count}</b></td><td>${a.z_score}</td></tr>`).join("")}</tbody></table></div>
    </div>
    <div class="card">
      <h3>Early-Warning Repeat-Risk Forecast (Next 2–4 Weeks — Estimate)</h3>
      <div class="table-wrap" style="max-height:280px;"><table><thead><tr><th>Risk</th><th>District / Block</th><th>Department</th><th>Recent 14d</th><th>Baseline 14d</th><th>Expected Repeats (4w)</th><th>Trend</th></tr></thead>
      <tbody>${fc.map((f) => `<tr><td>${badge(f.risk_tier)}</td><td>${f.district} / ${f.block_ward}</td><td>${f.department}</td><td>${f.recent_14d_count}</td><td>${f.baseline_14d_count}</td><td><b>${f.predicted_repeat_complaints_next_4w}</b></td><td>${f.trend_direction}</td></tr>`).join("")}</tbody></table></div>
    </div>
  `;
}

function renderInterventions(container) {
  const L = I18N[state.lang];
  const ivs = filterRows(state.data.interventions);
  if (!ivs.length) { container.innerHTML = `<div class="card">No interventions match filters.</div>`; return; }
  if (!state.selectedIvId || !ivs.some((x) => x.id === state.selectedIvId)) state.selectedIvId = ivs[0].id;
  const iv = ivs.find((x) => x.id === state.selectedIvId);
  const acc = ivs.filter((x) => x.officer_decision === "accepted" || x.officer_decision === "edited").length;
  const cls = ivs.filter((x) => x.action_status === "closed").length;

  container.innerHTML = `
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">Recommendations</div><div class="kpi-val">${ivs.length}</div></div>
      <div class="card"><div class="kpi-label">Accepted / Edited</div><div class="kpi-val">${acc}</div></div>
      <div class="card"><div class="kpi-label">Actions Closed</div><div class="kpi-val">${cls}</div></div>
      <div class="card"><div class="kpi-label">Action Closure Rate</div><div class="kpi-val">${acc ? Math.round((cls / acc) * 100) : 0}%</div></div>
    </div>
    <div class="card">
      <label>Select Intervention for Officer Decision</label>
      <select id="ivSel">${ivs.map((x) => `<option value="${x.id}" ${x.id === iv.id ? "selected" : ""}>${x.id} | ${x.district} / ${x.block_ward} (${x.officer_decision} / ${x.action_status})</option>`).join("")}</select>
      <div style="margin-top:0.8rem;">
        <span class="pill pill-review">🧑‍⚖️ ${L.humanReview}</span> <span class="pill pill-shadow">Confidence: ${iv.confidence_score}</span>
        <p><strong>Recommended Action:</strong> ${iv.recommended_action}</p>
        <p class="sub"><strong>Why:</strong> ${iv.explanation}</p>
      </div>
      <div class="controls-row">
        <div><label>Decision</label><select id="ivDec"><option value="accepted" ${iv.officer_decision === "accepted" ? "selected" : ""}>Accept</option><option value="edited" ${iv.officer_decision === "edited" ? "selected" : ""}>Edit</option><option value="rejected" ${iv.officer_decision === "rejected" ? "selected" : ""}>Reject</option></select></div>
        <div><label>Action Owner (Role Only)</label><input id="ivOwner" value="${iv.action_owner || `${iv.department} Block Nodal Officer`}" /></div>
        <div><label>Status</label><select id="ivStat"><option value="pending" ${iv.action_status === "pending" ? "selected" : ""}>pending</option><option value="in_progress" ${iv.action_status === "in_progress" ? "selected" : ""}>in_progress</option><option value="closed" ${iv.action_status === "closed" ? "selected" : ""}>closed</option></select></div>
      </div>
      <button class="btn btn-primary" id="btnSaveIv">Save Decision (Shadow Audit Session)</button>
      <span id="ivMsg" class="sub" style="margin-left:0.6rem;"></span>
    </div>
  `;
  document.getElementById("ivSel").onchange = (e) => { state.selectedIvId = e.target.value; renderInterventions(container); };
  document.getElementById("btnSaveIv").onclick = () => {
    iv.officer_decision = document.getElementById("ivDec").value;
    iv.action_owner = document.getElementById("ivOwner").value;
    iv.action_status = document.getElementById("ivStat").value;
    if (iv.action_status === "closed" && iv.after_repeat_rate == null) iv.after_repeat_rate = Number((iv.before_repeat_rate * 0.42).toFixed(4));
    state.data.audit_logs.unshift({ id: Date.now(), timestamp: new Date().toISOString(), event_type: "officer_decision", entity_id: iv.id, model_version: state.data.overview.model_version, inputs_hash: "session-demo", confidence_score: iv.confidence_score, human_review_required: true, officer_decision: iv.officer_decision, shadow_mode: true });
    document.getElementById("ivMsg").textContent = `Logged '${iv.officer_decision}' in session audit log.`;
  };
}

function renderImpact(container) {
  const ivs = filterRows(state.data.interventions).sort((a, b) => (b.after_repeat_rate != null) - (a.after_repeat_rate != null));
  if (!ivs.length) { container.innerHTML = `<div class="card">No interventions available.</div>`; return; }
  if (!state.selectedIvId || !ivs.some((x) => x.id === state.selectedIvId)) state.selectedIvId = ivs[0].id;
  const imp = state.data.impacts[state.selectedIvId];
  const clusters = filterRows(state.data.clusters);
  const c0 = clusters[0];

  container.innerHTML = `
    <div class="card">
      <label>Select Intervention for Before/After & Control Wards (DiD)</label>
      <select id="impSel">${ivs.map((x) => `<option value="${x.id}" ${x.id === state.selectedIvId ? "selected" : ""}>${x.id} — ${x.district} / ${x.block_ward} [${x.action_status}]</option>`).join("")}</select>
      <div class="kpi-grid" style="margin-top:0.8rem;">
        <div class="card"><div class="kpi-label">Treated Before</div><div class="kpi-val">${pct(imp.treated_before_rate)}</div></div>
        <div class="card"><div class="kpi-label">Treated After</div><div class="kpi-val">${imp.treated_after_rate != null ? pct(imp.treated_after_rate) : "Pending"}</div></div>
        <div class="card"><div class="kpi-label">Control Wards Change</div><div class="kpi-val">${pct(imp.control_after_rate)}</div></div>
        <div class="card"><div class="kpi-label">DiD Net Effect</div><div class="kpi-val">${imp.did_effect_pp != null ? `${imp.did_effect_pp} pp` : "Pending"}</div></div>
      </div>
      <div class="sub">${imp.confidence_note}</div>
      <div id="impChart" style="height:310px; margin-top:0.6rem;"></div>
    </div>
    ${c0 ? `<div class="card"><h3>What-If Repeat Reduction Estimator (ESTIMATE)</h3><div class="sub">Target: ${c0.id} (${c0.district} / ${c0.block_ward}) — Current Repeat Rate ${pct(c0.repeat_rate)}. At 80% field compliance, estimated post-action repeat rate: <b>${pct(c0.repeat_rate * 0.44)} – ${pct(c0.repeat_rate * 0.62)}</b>.</div></div>` : ""}
  `;
  document.getElementById("impSel").onchange = (e) => { state.selectedIvId = e.target.value; renderImpact(container); };
  const s = imp.weekly_series || [];
  Plotly.newPlot("impChart", [
    { x: s.map((x) => x.week), y: s.map((x) => x.treated_repeat_rate), name: "Treated Block", mode: "lines+markers" },
    { x: s.map((x) => x.week), y: s.map((x) => x.control_repeat_rate), name: "Control Wards", mode: "lines+markers" },
  ], { yaxis: { tickformat: ".0%" }, margin: { l: 45, r: 15, t: 15, b: 35 }, paper_bgcolor: "#131a2a", plot_bgcolor: "#131a2a", font: { color: "#e5e7eb" } });
}

function renderQuality(container) {
  const rq = state.data.resolution_quality[state.rqWindow];
  container.innerHTML = `
    <div class="card">
      <label>Closed-but-Repeated Window (N Days)</label>
      <div class="btn-group">
        ${["7", "14", "30"].map((w) => `<button class="btn ${state.rqWindow === w ? "active" : ""}" data-w="${w}">${w} Days</button>`).join("")}
      </div>
    </div>
    <div class="grid-2">
      <div class="card"><h3>Department Closure Quality</h3><div class="table-wrap"><table><thead><tr><th>Department</th><th>Median Close</th><th>SLA</th><th>Reopen</th><th>Closed→Repeat</th></tr></thead><tbody>${rq.by_department.map((d) => `<tr><td>${d.group_key}</td><td>${d.median_close_days}d</td><td>${d.sla_target_days}d</td><td>${pct(d.reopen_rate)}</td><td>${pct(d.closed_repeated_within_n_days_rate)}</td></tr>`).join("")}</tbody></table></div></div>
      <div class="card"><h3>Hotspot Blocks (Closed→Repeat ${state.rqWindow}d)</h3><div class="table-wrap"><table><thead><tr><th>Block</th><th>Closed→Repeat</th><th>Reopen</th><th>SLA Breach</th></tr></thead><tbody>${rq.top_hotspot_locations.map((l) => `<tr><td>${l.group_key}</td><td><b>${pct(l.closed_repeated_within_n_days_rate)}</b></td><td>${pct(l.reopen_rate)}</td><td>${pct(l.sla_breach_rate)}</td></tr>`).join("")}</tbody></table></div></div>
    </div>
  `;
  container.querySelectorAll("[data-w]").forEach((b) => { b.onclick = () => { state.rqWindow = b.dataset.w; renderQuality(container); }; });
}

function renderGovernance(container) {
  const g = state.data.governance;
  const p = g.pii_redacted_totals;
  container.innerHTML = `
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">Phones Redacted</div><div class="kpi-val">${p.phone.toLocaleString()}</div></div>
      <div class="card"><div class="kpi-label">Aadhaar-Like Redacted</div><div class="kpi-val">${p.aadhaar.toLocaleString()}</div></div>
      <div class="card"><div class="kpi-label">Names Redacted</div><div class="kpi-val">${p.name.toLocaleString()}</div></div>
      <div class="card"><div class="kpi-label">Addresses Redacted</div><div class="kpi-val">${p.address.toLocaleString()}</div></div>
      <div class="card"><div class="kpi-label">Audit Events</div><div class="kpi-val">${state.data.audit_logs.length}</div></div>
    </div>
    <div class="card">
      <h3>Immutable Shadow-Mode Audit Log</h3>
      <div class="table-wrap"><table><thead><tr><th>Timestamp</th><th>Event</th><th>Entity</th><th>Model</th><th>Inputs Hash</th><th>Confidence</th><th>Decision</th><th>Shadow Mode</th></tr></thead>
      <tbody>${state.data.audit_logs.slice(0, 60).map((l) => `<tr><td>${String(l.timestamp).slice(0, 19)}</td><td>${l.event_type}</td><td>${l.entity_id}</td><td>${l.model_version}</td><td><code>${String(l.inputs_hash).slice(0, 12)}…</code></td><td>${l.confidence_score ?? "-"}</td><td>${l.officer_decision || "pending"}</td><td>${l.shadow_mode}</td></tr>`).join("")}</tbody></table></div>
    </div>
  `;
}

function render() {
  renderTabs();
  const c = document.getElementById("pageContent");
  if (state.tab === "overview") renderOverview(c);
  else if (state.tab === "hotspots") renderHotspots(c);
  else if (state.tab === "clusters") renderClusters(c);
  else if (state.tab === "alerts") renderAlerts(c);
  else if (state.tab === "interventions") renderInterventions(c);
  else if (state.tab === "impact") renderImpact(c);
  else if (state.tab === "quality") renderQuality(c);
  else renderGovernance(c);
}

async function init() {
  const [snapRes, geoRes] = await Promise.all([fetch("/data/snapshot.json"), fetch("/data/mp_districts.geojson")]);
  state.data = await snapRes.json();
  state.geojson = await geoRes.json();

  const districts = [...new Set(state.data.geospatial.map((g) => g.district))].sort();
  const depts = [...new Set(state.data.hotspots.map((h) => h.department))].sort();

  document.getElementById("btnLangEn").onclick = () => { state.lang = "en"; document.getElementById("btnLangEn").classList.add("active"); document.getElementById("btnLangHi").classList.remove("active"); render(); };
  document.getElementById("btnLangHi").onclick = () => { state.lang = "hi"; document.getElementById("btnLangHi").classList.add("active"); document.getElementById("btnLangEn").classList.remove("active"); render(); };

  document.getElementById("roleSelect").onchange = (e) => {
    state.role = e.target.value;
    const wrap = document.getElementById("roleSubWrap");
    const sub = document.getElementById("roleSubSelect");
    if (state.role === "District Officer") {
      wrap.style.display = "block";
      sub.innerHTML = districts.map((d) => `<option>${d}</option>`).join("");
      state.roleSub = districts[0];
    } else if (state.role === "Department Officer") {
      wrap.style.display = "block";
      sub.innerHTML = depts.map((d) => `<option>${d}</option>`).join("");
      state.roleSub = depts[0];
    } else {
      wrap.style.display = "none";
      state.roleSub = "";
    }
    render();
  };
  document.getElementById("roleSubSelect").onchange = (e) => { state.roleSub = e.target.value; render(); };
  document.getElementById("nlSearch").oninput = (e) => {
    state.search = parseQuery(e.target.value);
    document.getElementById("parsedTags").innerHTML = state.search.tags.map((tg) => `<span class="pill pill-shadow">${tg}</span>`).join("");
    render();
  };

  render();
}

init();
