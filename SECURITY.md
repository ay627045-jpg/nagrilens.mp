# Security & Privacy Architecture — Nagrilens MP

## 1. Pre-Ingestion PII Redaction (`src/privacy/redactor.py`)
- Every incoming citizen grievance runs through `redact_text()` **before** database insertion (`src/db/models.py`), TF-IDF/embedding vectorization, or clustering.
- Redacted entity classes:
  - **Phone numbers** (`<PHONE>`): `+91`, `0`-prefixed, hyphen/space/dot-separated, and Devanagari digits (`०-९` normalized prior to matching).
  - **Aadhaar numbers** (`<AADHAAR>`): 12-digit patterns (`XXXX XXXX XXXX` / `XXXX-XXXX-XXXX` / contiguous) without colliding with complaint ticket IDs (`CM181-YYYY-NNNNNN`).
  - **Personal names** (`<NAME>`): English, Hinglish, and Hindi introducers (`my name is`, `S/o`, `D/o`, `Shri`, `Smt`, `मेरा नाम`, `शिकायतकर्ता श्री`, `द्वारा शिकायत`) while preserving administrative location names (`Ward`, `Block`, `District`).
  - **Street addresses & PINs** (`<ADDRESS>`): House/plot numbers, gali/mohalla/colony tokens, and 6-digit Indian PIN codes while retaining aggregated `Block` / `Ward` / `District` metadata.
  - **Emails & IDs** (`<EMAIL>`, `<ID>`): Email addresses and Samagra / Ration / Voter / Consumer IDs.
- **Verification Gate**: `contains_unredacted_numeric_pii()` runs across all synthetic records and `__tests__/dashboard.test.ts` scans `public/data/snapshot.json` to confirm zero raw phone/Aadhaar/email leaks in public artifacts.

## 2. Human-in-the-Loop Shadow Mode (`src/governance/guardrails.py`, `src/governance/audit.py`)
- `Settings.shadow_mode = True` (`src/config.py`) is strictly enforced: the backend cannot auto-close grievances, re-route live tickets, or notify citizens.
- Every cluster recommendation and officer action (`accepted` / `edited` / `rejected` + outcome tracking) writes an append-only row to `AuditLog` (`src/db/models.py`) with:
  - `inputs_hash` (deterministic SHA-256 of redacted input payload)
  - `model_version`
  - `confidence_score`
  - `human_review_required`
  - `shadow_mode = True`

## 3. Transport & HTTP Security Headers (`next.config.ts`)
- Production Next.js responses set:
  - `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload`
  - `Content-Security-Policy` (self + Leaflet map tiles/CDN only, `frame-ancestors 'none'`, `object-src 'none'`)
  - `X-Frame-Options: DENY`
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `Permissions-Policy: camera=(), microphone=(), geolocation=()`

## 4. Demo Role-Based Session & Route Protection (`lib/auth.ts`, `lib/authAccounts.ts`, `middleware.ts`)
- Demo passwords are verified via per-account salted `scrypt` hashes (`node:crypto.scryptSync` + `timingSafeEqual`) — zero real citizen accounts or PII.
- Sessions issue a signed HMAC-SHA256 `httpOnly` cookie (`nagrilens_session`, `sameSite=lax`, `secure` in production), keyed from `process.env.AUTH_SECRET` (set in Vercel Environment Variables).
- `middleware.ts` enforces role-based route boundaries on `/officer`, `/user`, and `/login` while keeping `/`, `/scorecard`, `/statistics`, and `/api/health` public for evaluation.

## 5. Reporting Vulnerabilities
- All data published in `public/data/snapshot.json` is strictly synthetic and aggregated at district/block/ward level. Never place real CM Helpline 181 citizen tickets or credentials in `public/` or git history.
