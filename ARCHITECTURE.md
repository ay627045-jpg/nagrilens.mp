# System Architecture — Nagrilens MP

Nagrilens MP shifts CM Helpline 181 operations from single-ticket routing to **grievance root-cause intelligence and repeat-complaint prevention** using a deterministic Python ML/analytics pipeline feeding a static Next.js 15 App Router dashboard (with optional FastAPI + SQLite/PostgreSQL backend locally).

## Pipeline & Serving Flow

```mermaid
flowchart LR
    Raw["Synthetic / De-identified Grievances (EN / HI / Hinglish)"] --> Redact["PII Redaction & SHA-256 Hash (src/privacy/redactor.py)"]
    Redact --> Tax["Multilingual Classifier (src/nlp/classifier.py)"]
    Redact --> Dup["Duplicate Thread Linking: Cos >= 0.82, 14d Window (src/intelligence/duplicates.py)"]
    Tax --> Clust["Spatio-Temporal HDBSCAN Clustering (src/intelligence/clustering.py)"]
    Dup --> Clust
    Clust --> Causes["Root-Cause & Evidence Reasoning (src/intelligence/root_causes.py)"]
    Causes --> Alerts["Rolling 14d Z-Score Alerts & Forecast (src/intelligence/alerts.py)"]
    Causes --> Impact["Before/After & DiD vs Control Wards (src/intelligence/impact.py)"]
    Alerts --> DB[(SQLite / PostgreSQL via src/db/models.py)]
    Impact --> DB
    DB --> Export["scripts/evaluate.py + scripts/export_vercel_snapshot.py"]
    Export --> Snap["public/data/snapshot.json + METRICS.md + verify-report.json"]
    Snap --> UI["Next.js 15 App Router SSR (/ & /scorecard)"]
    DB --> API["FastAPI REST API (src/api/routes.py)"]
```

## Directory Structure

| Path | Responsibility |
|---|---|
| `app/` | Next.js 15 App Router pages (`page.tsx`, `scorecard/page.tsx`, `api/health/route.ts`, `globals.css`) |
| `components/` | Interactive dashboard UI (`DashboardClient.tsx`, `MpMap.tsx`, `views/` tabs) |
| `lib/` | Shared TypeScript types (`types.ts`) and bilingual EN/HI UI strings (`i18n.ts`) |
| `src/privacy/` | Multilingual PII redactor and numeric leak detector (`redactor.py`) |
| `src/nlp/` | Text normalization, bilingual taxonomy classifier, embeddings (`tfidf-svd-128d` / `multilingual-e5-small`) |
| `src/intelligence/` | Duplicate thread linker, HDBSCAN clusterer, root-cause rules, alerts, DiD impact, resolution quality |
| `src/governance/` | Shadow-mode guardrails (`guardrails.py`) and SHA-256 audit logging (`audit.py`) |
| `src/api/` | FastAPI endpoints (`app.py`, `routes.py`) |
| `scripts/` | Pipeline runner, evaluation generator (`evaluate.py`), Vercel static snapshot exporter |
| `public/data/` | Aggregated zero-PII `snapshot.json`, `verify-report.json`, and simplified MP district GeoJSON |
| `tests/` & `__tests__/` | Python `unittest` suite + Vitest snapshot/redaction/schema verification suite |
