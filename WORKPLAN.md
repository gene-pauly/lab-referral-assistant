# WORKPLAN — Hungarian Lab-Referral AI Assistant

> Production system for a private EU healthcare clinic: read Hungarian laboratory
> referral documents (printed checkbox forms **and** handwriting), extract only the
> requested lab tests, match them to a live Google Sheets price list, answer
> approved-source questions, and draft Gmail replies for staff review —
> at **≥97% item-level accuracy** with **safe failure** (never guess).

**Owner:** shiny.dev1100 · **Started:** 2026-07-17 · **Status:** Scaffolding

---

## How to read this plan

Every step carries a status marker. Keep them current as work proceeds.

| Marker | Meaning     |
|--------|-------------|
| `[ ]`  | Not started |
| `[~]`  | In progress |
| `[x]`  | Done        |
| `[!]`  | Blocked / needs client input |
| `[-]`  | Descoped / deferred |

> **Scaffold status (2026-07-17):** a **runnable pilot scaffold** now exists and
> is verified end-to-end (see [README.md](README.md)). It runs with **no API
> keys** via a mock provider and swaps to real Claude vision with one env var.
> Items marked `[x]` below are implemented in the scaffold; `[~]` are scaffolded
> but need the real client data/provider to be production-complete; `[!]` are
> blocked on client data. The accuracy harness passes on the scripted sample set
> (100% item-level) — genuine accuracy is measured once real samples + provider
> are wired.

**Delivery is two-stage** (matching the client's ask):
- **PILOT** — Phases 0–7. Proves extraction + matching + safe failure + an accuracy report. This is what gets paid/graded first, on unseen samples.
- **FULL BUILD** — Phases 8–12. RAG Q&A, Gmail, provider modularity finalized, security/GDPR hardening, deployment & handover.

The pilot's technical core **must survive into the full system** — build it to keep, not to throw away.

---

## Reference: the two document archetypes (from client samples)

- **A. Structured checkbox form (SYNLAB):** dense multi-column grid. Each row =
  `[checkbox] · test name · internal code# · tube-type letter`.
  Tube legend: `L`=Lila/EDTA, `K`=Kék/Citrát, `N`=Nativ, `F`=Szürke/fluorid,
  `V`=Vizeletes cső, `SZ`=Széklet tartály. Extract **only X-marked rows**.
- **B. Free handwritten request:** no form; e.g. *"Kérem nevezett gyermek Cöliákia
  HLA vizsgálatát!"*. Needs handwriting OCR + semantic mapping to the catalog.

The engine must **auto-route** each upload to path A or B (and handle "both on one page").

---

## Proposed stack (adjust before Phase 0 sign-off)

- **Backend:** Python 3.12 + FastAPI (async), Pydantic models, task queue for the pipeline.
- **Frontend:** React + Vite, built as an **embeddable widget** (web component / inline iframe) — **not a popup**. SSE for live status.
- **AI:** provider-abstracted (`vision()`, `generate()`, `embed()`); v1 uses one provider behind the interface.
- **Data:** Google Sheets API (price list), Gmail API (drafts), vector store for RAG (Phase 8).
- **Ops:** Docker Compose, `.env` config, ephemeral file storage w/ guaranteed deletion, PII-redacting logs.

---

# PILOT

## Phase 0 — Project scaffold & foundations
- [ ] 0.1 Initialize repo (client's GitHub), `main` + branch strategy, license/ownership note
- [x] 0.2 Monorepo layout: `/backend/app`, `/backend/static`, `/data`, `/eval`, `/docs`
- [~] 0.3 `docker-compose.yml` + backend Dockerfile (worker/frontend images: full build)
- [x] 0.4 `.env.example` + config loader (secrets never committed)
- [x] 0.5 Backend skeleton: FastAPI app, `/api/health`, logging (PII-free — sizes/stages only)
- [x] 0.6 **AI provider abstraction** (`extract`) + adapters: mock, Claude; OpenAI/Gemini stubs
- [x] 0.7 Core Pydantic domain models (`ExtractionResult`, `MatchedTest`, `Decision`, `AssistantResult`)
- [ ] 0.8 CI: lint, type-check, unit-test workflow
- [x] 0.9 `README` (run locally in one command)

## Phase 1 — Reference data & canonical test catalog
- [!] 1.1 Obtain sample Google Sheets price list from client *(blocked on client data)*
- [~] 1.2 Ingestion → normalized catalog (CSV done; live Sheets is a documented extension point)
- [x] 1.3 **Canonical test catalog** keyed by stable IDs (seeded from SYNLAB form + sample list)
- [~] 1.4 **Synonym / abbreviation dictionary** loaded (`synonyms.sample.json`; real dict blocked `[!]`)
- [~] 1.5 **Clinic rules**: packages, category expansions, one-row-many, diagnosis-exclusion (sample; real blocked `[!]`)
- [x] 1.6 Tube-type legend (L/K/N/F/V/SZ) carried on catalog entries
- [x] 1.7 Catalog validation + accent-tolerant fuzzy index (name/alt/abbrev → canonical ID)

## Phase 2 — Document ingestion & preprocessing
- [x] 2.1 Upload endpoint: images + PDF, size/type validation
- [~] 2.2 PDF handling: detects PDF, rasterizes page 1 if PyMuPDF present (else asks for image)
- [~] 2.3 Preprocessing: EXIF-rotation, autocontrast, resize (full deskew/shadow removal: full build)
- [x] 2.4 Quality gate: low-resolution/quality → "please re-upload" flag
- [x] 2.5 **Secure temp handling**: uploads processed in memory, never written to disk
- [x] 2.6 Document-type router: form / free-text (vision model classifies; mock uses size+filename)

## Phase 3 — Extraction engine (the core)
### Path A — structured checkbox form  *(vision-model driven; prompt + schema defined)*
- [~] 3A.1 Table/region detection — delegated to the vision model via `EXTRACTION_INSTRUCTIONS`
- [~] 3A.2 Row parsing: `[checkbox] · name · code# · tube-letter` (schema fields defined)
- [~] 3A.3 **Checkbox / X-mark detection** (the key hard problem; real model, tuned in pilot)
- [~] 3A.4 OCR row text — Hungarian, accented chars (real model)
- [x] 3A.5 Emit only marked rows as candidate items (pipeline contract)
### Path B — free handwriting
- [~] 3B.1 Handwriting OCR (vision model) for free-text requests
- [~] 3B.2 Intent/entity extraction → candidate test names (e.g. "Cöliákia HLA")
### Shared canonicalization + rules
- [x] 3.5 Canonicalize candidates → catalog IDs (exact + difflib + token-subsequence)
- [x] 3.6 **Rule engine:** one-row-many, package/category expansion, **diagnosis excluded**
- [x] 3.7 De-duplicate + keep highest-confidence match per test
- [x] 3.8 **Confidence scoring** (extractor × match × image-quality × rule certainty)

## Phase 4 — Price matching (live Google Sheets)
- [x] 4.1 Match canonical tests → catalog rows by official + alternative names
- [~] 4.2 No retraining on price change (pure lookup); **live** Sheets refresh is the extension point
- [x] 4.3 Attach price, prep, fasting, turnaround, notes to each matched item
- [x] 4.4 **Never invent a price** — unmatched → flagged, not fabricated
- [x] 4.5 Result assembly: matched + subtotal + confirm/unmatched buckets

## Phase 5 — Confidence gate & uncertain-case handling
- [x] 5.1 Configurable thresholds → `accept` / `confirm` / `reject`
- [x] 5.2 Action: **ask for a better image** (low image quality flag)
- [x] 5.3 Action: **show items for confirmation** before finalizing (confirm bucket)
- [x] 5.4 Action: **route to human review** (reject → `requires_human_review`)
- [x] 5.5 Hard rule: **system must not guess** — low signal never silently accepted

## Phase 6 — Embedded web assistant (pilot UI)
- [x] 6.1 Embeddable widget (inline, **not popup**), responsive desktop + mobile
- [x] 6.2 Upload UI (drag/drop + browse), file preview
- [x] 6.3 **Live status stream** (NDJSON): Uploading → Reading → Finding → Checking prices → Preparing
- [x] 6.4 Results view: matched tests, prices, tube, confidence; subtotal
- [~] 6.5 Confirmation buckets shown; interactive confirm/re-upload actions (full build)
- [~] 6.6 Hungarian UI strings done; full accessibility pass (full build)

## Phase 7 — Accuracy evaluation harness (pilot deliverable)
- [x] 7.1 **Ground-truth format** for expected results per document
- [~] 7.2 Ingest labeled dev samples + expected results (sample set; real set blocked `[!]`)
- [x] 7.3 Metrics **separately**: missed · wrongly-added · price-match · uncertain-handling
- [x] 7.4 Item-level accuracy vs the **≥97%** target
- [x] 7.5 **Accuracy report** generator (per-doc + aggregate, console + JSON)
- [!] 7.6 Dry-run on unseen samples → tune thresholds & dictionaries *(needs client data + provider)*
- [ ] 7.7 **PILOT SIGN-OFF:** report delivered, target met, core approved

---

# FULL BUILD

## Phase 8 — Knowledge-based Q&A (closed-domain RAG)
- [ ] 8.1 Ingest **approved sources only**: website content, FAQ, clinic rules, reply templates, Sheet data
- [ ] 8.2 Chunk + embed → vector store
- [ ] 8.3 Retrieval-grounded answering; cite source
- [ ] 8.4 **Hard guardrail:** never use external/other-clinic medical info
- [ ] 8.5 **Refuse-when-unsupported:** if no approved answer, say so + offer human help
- [ ] 8.6 Grounding eval set (no-hallucination checks)

## Phase 9 — Gmail integration (Google Workspace)
- [ ] 9.1 Gmail API auth via **client-owned** service account / OAuth
- [ ] 9.2 Read incoming emails
- [ ] 9.3 Generate **reply draft in the original thread**
- [ ] 9.4 Apply label (e.g. "AI review required")
- [ ] 9.5 **No auto-send in v1** — staff reviews/edits/sends
- [ ] 9.6 (Later phase) opt-in auto-send for approved-safe question types only

## Phase 10 — AI provider modularity (finalize)
- [ ] 10.1 Second provider adapter (prove swappability: OpenAI ↔ Gemini ↔ Claude ↔ other)
- [ ] 10.2 Config-driven provider selection per capability (vision / text / embed)
- [ ] 10.3 Regression suite so a provider swap is testable, app stays provider-independent

## Phase 11 — Security, GDPR & ops hardening
- [ ] 11.1 Guaranteed auto-deletion of temp uploads (verified, tested)
- [ ] 11.2 Sensitive data **never in logs** (redaction verified end-to-end)
- [ ] 11.3 Access control (RBAC) + basic **audit logging**
- [ ] 11.4 Data-residency/provider choice compatible with EU/GDPR
- [ ] 11.5 **Full data-flow documentation** (for client's lawyer review)
- [ ] 11.6 Secret management; all service accounts client-owned & client-paid
- [ ] 11.7 Threat/PII review pass

## Phase 12 — Deployment & handover
- [ ] 12.1 Production Docker Compose; self-host runbook
- [ ] 12.2 Setup + deployment documentation (one-time, no hidden monthly dependency)
- [ ] 12.3 Config for client-owned Google/AI service accounts
- [ ] 12.4 Handover to client's GitHub + walkthrough
- [ ] 12.5 Post-deploy smoke tests + accuracy re-check on production

---

## Open questions for the client (resolve to unblock `[!]` items)
- [ ] Q1 Google Sheets price-list structure + a live/sample copy
- [ ] Q2 Synonym/abbreviation dictionary format + coverage
- [ ] Q3 Clinic-specific rules: package definitions, category expansions, diagnosis-exclusion list
- [ ] Q4 Labeled dev samples + expected results; size of unseen test set
- [ ] Q5 Expected daily document volume (sizing) & peak
- [ ] Q6 Data-residency constraint on AI provider (EU-only?) for GDPR
- [ ] Q7 Which AI provider for v1 production
- [ ] Q8 Website/FAQ approved content sources for RAG (Phase 8)

---

## Changelog
- 2026-07-17 — Initial WORKPLAN created from posting + 2 client samples (SYNLAB form + handwritten note).
- 2026-07-17 — **Runnable pilot scaffold built & verified** (Phases 0–7 mostly `[x]`/`[~]`).
  FastAPI backend + embedded widget + provider abstraction (mock + Claude) + full
  pipeline + accuracy harness (100% on the scripted sample set). Runs with no API
  keys; `AI_PROVIDER=anthropic` enables real Claude vision. See [README.md](README.md).
