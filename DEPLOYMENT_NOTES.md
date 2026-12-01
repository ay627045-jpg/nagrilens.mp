# Deployment & Pilot Rollout Notes — CM Helpline 181 (Madhya Pradesh)

This document outlines a safe, staged transition from the synthetic prototype to a **real, de-identified pilot** in Madhya Pradesh before any operational integration.

---

## 1. Pilot Scope (8–12 Weeks)

| Dimension | Pilot Specification | Rationale |
|---|---|---|
| **Department** | **1 Department** — e.g., *Public Health Engineering Department (PHED)* | High volume of localized physical-asset & repeat water complaints; clear SLA standards (3–14 days). |
| **Geography** | **3–5 Districts** (mix of urban + rural blocks, e.g., Bhopal, Indore, Sagar, Rewa, Jabalpur) | Covers Malwa, Bundelkhand, Baghelkhand, and Central MP linguistic/Hinglish variations. |
| **Duration** | **8–12 Weeks** | Sufficient to capture baseline seasonality, multiple SLA cycles, and post-intervention repeat rates. |
| **Execution Mode** | **Strict Shadow Mode** | System recommends & logs only; officers retain 100% decision authority. |

---

## 2. Pre-Pilot Data Governance & Privacy Gate (Before Week 1)

1. **Upstream De-identification at Source**:
   - Strip citizen phone numbers, Aadhaar/Samagra IDs, complainant names, and exact house addresses in an isolated ETL staging zone **prior** to exporting records to the analytics store.
   - Run `src/privacy/redactor.py` as a defense-in-depth second pass on free-text grievance descriptions and resolution notes; block persistence if `contains_unredacted_numeric_pii()` triggers.
2. **Spatial Aggregation Floor**:
   - Restrict location granularity to **Block / Gram Panchayat / Urban Ward** (`>= 20` households). Suppress or merge cells with fewer than 5 monthly complaints to prevent indirect re-identification.
3. **Non-Punitive Charter**:
   - Explicitly prohibit using cluster outputs, reopen flags, or `closure_without_resolution` signals for automated disciplinary scoring, ACR deductions, or complainant blacklisting.

---

## 3. Phased 12-Week Pilot Schedule

### Weeks 1–3: Historical Calibration & Multilingual Validation
- Ingest 6–12 months of historical **de-identified** CM Helpline 181 tickets for the selected department across the 3–5 pilot districts.
- Enable full local `intfloat/multilingual-e5-small` (or IndicBERT/MuRIL) embeddings on an on-premise state NIC / SDC GPU/CPU server (zero external API calls).
- Calibrate category macro F1, duplicate similarity threshold (`0.78–0.85`), and HDBSCAN `min_cluster_size` against district officer spot-checks of 200 historical threads.

### Weeks 4–7: Live Daily Shadow Mode (Observe & Log)
- Run daily overnight batch pipeline (`run_pipeline.py` incremental mode) on incoming de-identified tickets.
- Surface recurring clusters, SLA/reopen signals, emerging alerts, and playbook recommendations to nominated Nodal Officers via the read-only dashboard.
- Collect mandatory `Accept / Reject / Edit` feedback and rationale in `audit_logs`.

### Weeks 8–12: Preventive Action Tracking & Impact Evaluation
- Track field actions recorded by officers on accepted clusters (`pending -> in_progress -> closed`).
- Measure **30-day post-action repeat-complaint rate** in intervened blocks vs. matched non-intervened control blocks (difference-in-differences).
- Audit error modes: false-positive alerts, Hindi/Bundeli/Malwi dialect misses, and officer workload feedback.

---

## 4. Production Readiness & Exit Criteria

Advance beyond shadow mode only if all pilot gates pass:
1. **Zero PII leakage** verified across weekly manual audits of 500 sampled texts and all dashboard views.
2. **Officer recommendation acceptance/edit rate >= 65%** with median review time < 2 minutes per cluster.
3. **Statistically meaningful reduction in 14-day/30-day repeat complaint rate** in intervened blocks vs. baseline.
4. **State IT / NIC Security Sign-off** on PostgreSQL encryption at rest, RBAC authentication (district-scoped views), and immutable `audit_logs` retention policy.
