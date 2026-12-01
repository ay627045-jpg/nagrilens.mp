# Evaluation Metrics Report (Synthetic Data)

> **IMPORTANT NOTICE:** All numbers below are measured on **synthetic de-identified data** 
> (`20,000` multilingual Hindi/English/Hinglish grievances generated with `seed=42`) and 
> **simulated officer feedback**. They demonstrate pipeline capability and should not be 
> cited as field performance on live CM Helpline 181 production tickets.

## 1. Summary Scorecard

| Metric | Value | Notes |
|---|---:|---|
| Corpus Size (De-identified) | 20,000 | Hindi + English + Hinglish (synthetic) |
| Embedding Backend | `tfidf-svd-128d` | Local, zero paid APIs |
| Classification Macro F1 (Category) | **1.0000** | Stratified 80/20 held-out split |
| Classification Macro F1 (Sub-Category) | **1.0000** | Stratified 80/20 held-out split (20 classes) |
| Per-Language Sub-Category F1 (EN / HI / Hinglish) | **1.0000 / 1.0000 / 1.0000** | Stored synthetic corpus predictions |
| Cluster Category Purity (All / Planted) | **98.4% / 99.2%** | Across 44 clusters / 40 planted |
| Planted Pattern Detection Recall | **6/6** (100%) | Localized spatio-temporal HDBSCAN |
| Root-Cause Taxonomy Accuracy (Planted) | **100.0%** | Across 5 root-cause classes |
| Simulated Officer Acceptance Rate | **81.8%** | Accepted + Edited out of 44 clusters |
| Simulated Action Closure Rate | **66.7%** | Closed out of accepted/edited interventions |
| Repeat-Complaint Rate (Before → After) | **66.2% → 28.3%** (-57.3%) | Simulated post-closure impact window |
| Mean Time-to-Detect (Emerging Issue) | **0.83 days** | Rolling 14d baseline + z-score >= 3.8 |

## 2. Time-to-Detect on Planted Root-Cause Patterns

| Pattern ID | Root-Cause Class | District / Block | Time-to-Detect (Days) |
|---|---|---|---:|
| `PAT_HANDPUMP_BHOPAL` | `infrastructure_fault` | Bhopal / Berasia Block | 2 days |
| `PAT_FAKE_CLOSURE_INDORE` | `closure_without_resolution` | Indore / Depalpur Block | 0 days |
| `PAT_STAFF_GAP_REWA` | `resource_gap` | Rewa / Mauganj Block | 0 days |
| `PAT_EKYC_SAGAR` | `process_failure` | Sagar / Khurai Block | 2 days |
| `PAT_COORD_JABALPUR` | `coordination_gap` | Jabalpur / Adhartal Ward-44 | 1 days |
| `PAT_DRAIN_GWALIOR` | `infrastructure_fault` | Gwalior / Morar Ward-22 | 0 days |

## 3. Pipeline & Resolution-Quality Diagnostics

- **Linked Near-Duplicate Issue Threads:** 2,237
- **Root-Cause Clusters Surfaced:** 44
- **Emerging Anomaly Alerts Triggered:** 10
- **Overall Synthetic Repeat Rate:** 14.3%
- **Overall Synthetic Reopen Rate:** 7.7%
- **Overall Synthetic SLA Breach Rate:** 45.1%
- **Shadow Mode Enforced:** `True`
