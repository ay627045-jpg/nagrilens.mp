# Nagrilens MP — CM Helpline 181 Grievance Root-Cause Intelligence

- **Live Dashboard:** https://nagrilens-mp.vercel.app/ | **Statistics:** https://nagrilens-mp.vercel.app/statistics | **Scorecard:** https://nagrilens-mp.vercel.app/scorecard | **Role Login:** https://nagrilens-mp.vercel.app/login | **Health API:** https://nagrilens-mp.vercel.app/api/health
- **1-Line Pitch:** Decision-support intelligence for CM Helpline 181 (Madhya Pradesh) that links recurring Hindi/English/Hinglish complaints, diagnoses service-delivery root causes, and recommends preventive interventions to **reduce repeat complaints** in strict shadow mode.
- **Problem -> Solution -> Impact:** High repeat rates stem from unaddressed infrastructure faults, premature telephonic closures, staffing gaps, portal errors, and inter-dept delays -> PII-redacted HDBSCAN clustering (`44` clusters across `2,237` duplicate threads) + rule/retrieval playbooks + Difference-in-Differences impact tracking -> **6/6 (100%)** planted root-cause recall, **0.83d** mean time-to-detect, and **66.2% -> 28.3% (-57.3%)** simulated repeat-complaint reduction (`scripts/evaluate.py`, `METRICS.md`).

## 6-Criteria Judge Evidence (All Numbers Reproducible via `npm run verify`)
- **Problem Statement Alignment:** Repeat-complaint loop across 8 views, 5 root-cause classes, N-day closed-repeat signals (`src/intelligence/resolution_quality.py`), DiD impact (`components/views/ImpactView.tsx`), and Bhopal-centered MP-locked Leaflet choropleth (`components/MpMap.tsx`, `public/data/mp_districts.geojson`).
- **Code Quality:** Strict Next.js 15 App Router + TypeScript (`0` `tsc --noEmit` errors, `0` ESLint warnings in `app/`, `components/`, `lib/`) + typed Python 3.11+ modules (`src/`).
- **Security & Privacy:** Pre-NLP PII scrubber removes phones, Aadhaar, names, addresses, emails, and Samagra IDs (`13,600+` redacted across 20k records in `src/privacy/redactor.py`); `shadow_mode=True` (`src/governance/guardrails.py`); SHA-256 `inputs_hash` (`src/governance/audit.py`); HSTS, CSP, `X-Frame-Options: DENY`, `nosniff` (`next.config.ts`, `SECURITY.md`).
- **Efficiency:** Static SSR prerendering (`app/page.tsx`, `app/scorecard/page.tsx`) over precomputed `public/data/snapshot.json` (`588.5 KB`), `122 kB` First Load JS (`/`), `106 kB` (`/scorecard`), zero runtime ML on Vercel, calibrated `10` high-signal alerts (`src/intelligence/alerts.py`).
- **Testing:** `40` automated tests passing (`28` Python `unittest` incl. `22` multilingual PII subtests in `tests/` + `12` Vitest incl. auth/RBAC middleware in `__tests__/dashboard.test.ts`), plus automated GitHub Actions CI (`.github/workflows/ci.yml`).
- **Accessibility:** WCAG 2.1 AA skip link (`app/layout.tsx`), `html[lang]` EN/HI toggle, WAI-ARIA `tablist`/`tabpanel` keyboard arrow nav (`components/DashboardClient.tsx`), `th[scope="col"]`, `:focus-visible` + `prefers-reduced-motion` (`app/globals.css`), and paired drill-down tables.

> **Honest Limitations & Synthetic Data Notice:** All `20,000` grievances and outcomes are **synthetic de-identified data** (`Demo data - synthetic` footer). Classifier `macro F1 = 1.0000` reflects clean lexical separation across synthetic templates; local offline fallback uses `tfidf-svd-128d` with bilingual anchors instead of `intfloat/multilingual-e5-small`; Vercel demo edits persist in `localStorage`.

---

## Architecture

```mermaid
flowchart LR
    GEN["Synthetic Generator<br/>(20k HI / EN / Hinglish)"] --> RED["Privacy Layer<br/>PII Redactor + SHA-256"]
    RED --> DB[("SQLite / PostgreSQL<br/>De-identified + Audit Log")]
    RED --> NLP["Multilingual NLP<br/>LangDetect + Embeddings + Classifier"]
    NLP --> DUP["Duplicate Linker<br/>Cosine + Block/Ward + 14d"]
    DUP --> CLU["HDBSCAN Clustering<br/>5 Root-Cause Classes"]
    CLU --> RQ["Resolution Quality<br/>Reopen, SLA, Closed->Repeat"]
    CLU --> ALT["Emerging Alerts<br/>14d Baseline + Z-Score"]
    RQ --> REC["Recommender<br/>Playbooks + Confidence + Why"]
    ALT --> REC
    REC -->|"Shadow Mode Only"| API["FastAPI (:8000) / Streamlit (:8501)"]
    DB -->|"export_vercel_snapshot.py"| SNAP["public/data/snapshot.json"]
    SNAP --> NEXT["Next.js App Router + Leaflet (Vercel)"]
```

## Setup & Verification Commands

```bash
# 1. Verify everything (TypeScript + ESLint + Vitest + Next.js build + 26 Python tests)
npm run verify

# 2. Run local Python FastAPI + Streamlit stack
pip install -r requirements.txt
python scripts/run_demo.py

# 3. Regenerate synthetic 20k DB, METRICS.md, and Vercel snapshot
python scripts/run_demo.py --prepare-only --rebuild
python scripts/export_vercel_snapshot.py
```

## Documentation
- Full Brief Mapping: [REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md)
- Reproducible Synthetic Evaluation: [METRICS.md](METRICS.md) & [Live Scorecard](https://nagrilens-mp.vercel.app/scorecard)
- Real-Data Pilot Plan (1 Dept, 3–5 Districts, 8–12 Weeks): [DEPLOYMENT_NOTES.md](DEPLOYMENT_NOTES.md)
