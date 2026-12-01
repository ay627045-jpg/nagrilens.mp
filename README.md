# Nagrilens MP — CM Helpline 181 Grievance Root-Cause Intelligence & Repeat-Complaint Prevention

A locally runnable, open-source prototype for **CM Helpline 181 (Madhya Pradesh)** designed to **reduce repeat citizen complaints** by detecting recurring service-delivery root causes, surfacing premature/paper closures, flagging emerging spatial-temporal spikes, and recommending preventive officer interventions in **strict shadow mode**.

> **Synthetic Data Notice:** No real citizen data is used. All 20,000 grievances (Hindi, English, and Hinglish) and evaluation numbers in [METRICS.md](METRICS.md) are generated synthetically with planted service-delivery root-cause patterns.

---

## Architecture

```mermaid
flowchart LR
    GEN["Synthetic Grievance Generator<br/>(20k HI / EN / Hinglish)"] --> RED["Privacy Layer<br/>PII Redactor + SHA-256 Hash"]
    RED --> DB[("SQLite / PostgreSQL<br/>De-identified Store + Audit Log")]
    RED --> NLP["Multilingual NLP<br/>LangDetect + Normalize + Embeddings + Classifier"]
    NLP --> DUP["Duplicate Linker<br/>Cosine Sim + Block/Ward + 14d Window"]
    DUP --> CLU["Root-Cause Clustering<br/>HDBSCAN (Service + Geo + Time) + 5-Class Taxonomy"]
    CLU --> RQ["Resolution Quality<br/>Reopen Rate, SLA Breach, Closed→Repeat"]
    CLU --> ALT["Emerging Alerts<br/>14d Rolling Baseline + Anomaly Z-Score"]
    RQ --> REC["Intervention Recommender<br/>Rule + Retrieval + Why + Confidence"]
    ALT --> REC
    REC -->|"Shadow Mode (Recommend & Log Only)"| API["FastAPI Backend (:8000)"]
    DB --> API
    API --> UI["Streamlit Dashboard (:8501)"]
    DB -->|"export_vercel_snapshot.py"| SNAP["Precomputed /public/data/*.json"]
    SNAP --> NEXT["Next.js App Router + Leaflet (Vercel Live)"]
```

---

## Live Deployment & Dual-Stack Architecture

- **Live Vercel Dashboard (Next.js App Router + TypeScript + Leaflet):** https://nagrilens-mp.vercel.app
  - Precomputed `/public/data/snapshot.json` (`~588 KB`) and `/public/data/mp_districts.geojson` (`52` MP districts) — zero heavy ML at runtime.
  - **Bhopal-Centered, MP-Locked Leaflet Map:** Locked to Madhya Pradesh (`center: [23.2599, 77.4126]`, `zoom: 6.5`, strict `maxBounds`), permanent `"Bhopal - State HQ"` badge, district choropleth, block drill-down, metric toggle, and monthly time slider.
  - **Demo Persistence & Security:** Browser `localStorage` persistence (`Demo Mode` labeled) for officer `Accept / Reject / Edit` + audit trail, strict CSP/frame/referrer HTTP security headers in `next.config.ts`, and WCAG 2.1 AA semantic landmarks, `role="tablist"`, keyboard focus rings, and bilingual `EN / हिन्दी` support.
- **Full Python ML & Operational Stack (`src/`, `dashboard/`):** FastAPI + SQLAlchemy + HDBSCAN + Streamlit decision-support UI (`python scripts/run_demo.py`).

---

## Core Capabilities & Guardrails

1. **Privacy by Design ([src/privacy/redactor.py](src/privacy/redactor.py))**:
   - Redacts Indian phone numbers (`+91`, `0`, STD landlines, Devanagari digits), 12-digit Aadhaar-like numbers, English/Hindi/Hinglish person names, and street/house/PIN addresses **before** any NLP or database persistence.
   - Dashboard and API expose **aggregated block/ward locations only** — zero individual complainant coordinates or identifiers.
2. **Multilingual NLP & Classification ([src/nlp/](src/nlp/))**:
   - Detects Hindi (`hi`), English (`en`), and Hinglish (`hinglish`), normalizes Unicode/Devanagari digits and Hinglish variants, encodes using `intfloat/multilingual-e5-small` (with deterministic offline `tfidf-svd-128d` fallback), and evaluates category/sub-category macro F1.
3. **Duplicate Linking & Issue Threads ([src/intelligence/duplicates.py](src/intelligence/duplicates.py))**:
   - Links near-duplicate complaints within the same department, block/ward, and 14-day window using cosine similarity + Union-Find.
4. **Root-Cause Clustering & Resolution Quality ([src/intelligence/clustering.py](src/intelligence/clustering.py), [src/intelligence/resolution_quality.py](src/intelligence/resolution_quality.py))**:
   - HDBSCAN clustering over semantic + spatio-temporal features mapped to 5 root-cause classes: `infrastructure_fault`, `closure_without_resolution`, `resource_gap`, `process_failure`, and `coordination_gap`.
   - Tracks reopen rate, median/p90 close time vs. department SLA, and "closed but repeated within 14 days".
5. **Shadow Mode & Immutable Audit Trail ([src/governance/](src/governance/))**:
   - `shadow_mode=True` enforced across config, pipeline, and API.
   - Every recommendation carries an explanation, confidence score, and `"human_review_required": true`.
   - Zero automated adverse action against complainants or officers.
   - Every model output and officer decision (`accepted`, `rejected`, `edited`, `action_status`) is logged with `model_version` and SHA-256 `inputs_hash`.

---

## Setup & One-Command Demo

### Option A: Local Python (Zero external setup, SQLite)
```bash
pip install -r requirements.txt
python scripts/run_demo.py
```
Or with `make`:
```bash
make demo
```
Services started locally:
- **Streamlit Dashboard:** http://localhost:8501
- **FastAPI Docs:** http://localhost:8000/docs

### Option B: Docker Compose (with PostgreSQL)
```bash
docker compose up --build
```

### Run Tests & Evaluation
```bash
python -m unittest discover -s tests -v
python scripts/evaluate.py --seed-demo-feedback
npm run typecheck && npm run lint && npm test && npm run build
```

---

## Documentation & 6-Criteria Judge Evidence Matrix

| Evaluation Criterion | Where Implemented & Verified |
|---|---|
| **Problem Statement Alignment** | Focuses on repeat prevention: duplicate threading ([duplicates.py](src/intelligence/duplicates.py)), 5-class root-cause HDBSCAN ([clustering.py](src/intelligence/clustering.py)), `closed→repeated within N days` ([resolution_quality.py](src/intelligence/resolution_quality.py)), DiD impact & What-If ([ImpactView.tsx](components/views/ImpactView.tsx)), and Bhopal-centered MP-locked map ([MpMap.tsx](components/MpMap.tsx)). |
| **Code Quality** | Strict TypeScript (`tsconfig.json`, `0` ESLint warnings/errors) + modular Python (`src/` typed with docstrings). |
| **Security & Privacy** | Pre-NLP PII scrubbing for phones, Aadhaar, names, addresses, emails, and Samagra IDs ([redactor.py](src/privacy/redactor.py)), shadow mode (`shadow_mode=True`), SHA-256 audit hashes ([audit.py](src/governance/audit.py)), and CSP/HSTS/X-Frame headers ([next.config.ts](next.config.ts)). |
| **Efficiency** | Server-side prerendered Next.js App Router (`app/page.tsx`) over precomputed `public/data/snapshot.json` (`588 KB`), zero runtime ML on Vercel, calibrated 10 high-signal alerts (`0.83d` mean TTD). |
| **Testing & CI** | **26** Python `unittest` tests (`tests/`) + **5** Vitest tests (`__tests__/dashboard.test.ts`) + automated GitHub Actions CI (`.github/workflows/ci.yml`). |
| **Accessibility (WCAG 2.1 AA)** | Skip-to-content link, `lang` toggle sync, WAI-ARIA `tablist`/`tabpanel` keyboard arrow nav, `th[scope="col"]`, `:focus-visible` rings, high-contrast dark palette, and paired map drill-down tables. |

- Evaluation Results (Synthetic): [METRICS.md](METRICS.md)
- Real-Data Pilot Plan (1 Dept, 3–5 Districts, 8–12 Weeks): [DEPLOYMENT_NOTES.md](DEPLOYMENT_NOTES.md)
