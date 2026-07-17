# Hungarian Lab-Referral AI Assistant — Pilot Scaffold

Reads Hungarian laboratory referral documents (printed **checkbox forms** and
**handwritten free-text notes**), extracts **only the requested tests**, matches
them to a price list, scores confidence, safely handles uncertain cases, and
streams live status into an **embedded** web widget (not a popup).

This is the **paid-pilot technical core** from the project plan ([WORKPLAN.md](WORKPLAN.md)):
Phases 0–7. It runs **with zero API keys** using a mock provider, and swaps to
**real Claude vision** by setting one env var.

---

## Quick start (no API keys)

```bash
cd backend
python -m pip install -r requirements.txt      # fastapi, uvicorn, pydantic, python-multipart, Pillow
python -m uvicorn app.main:app --reload --port 8000
```

Open **http://127.0.0.1:8000/** → drag a referral image onto the widget → watch
the live status → see extracted tests, prices, and the confirm/human-review
buckets.

> The **mock** provider returns scripted extractions for the two client sample
> archetypes (SYNLAB checkbox form, handwritten note) so the demo works offline
> and deterministically. Routing is by image size/aspect or a filename hint
> (`form`/`synlab` → form; `note`/`hand`/`hla` → free-text).

### Accuracy report (pilot deliverable)

```bash
cd backend
python -m app.eval.evaluate               # prints the report to the console
python -m app.eval.evaluate --json out.json
```

Measures — **separately**, as the brief requires — missed tests, incorrectly
added tests, price-match correctness, and uncertain-case handling; reports
item-level precision / recall / F1 vs the **≥97%** target.

---

## Switch to real Claude vision

```bash
pip install anthropic
export AI_PROVIDER=anthropic
export ANTHROPIC_API_KEY=sk-ant-...        # client-owned key
# optional: export ANTHROPIC_MODEL=claude-opus-4-8   (default)
```

Put real anonymized referral images in `samples/` and run the server or the eval
harness against them. Nothing else changes — the pipeline depends only on the
provider interface. (`openai` and `gemini` adapters are stubbed to prove
swappability — fill one in if the client selects it for v1.)

---

## What maps to the brief

| Brief requirement | Where |
|---|---|
| Embedded assistant, **not a popup**, desktop+mobile | [backend/static/](backend/static/) — inline `#lab-referral-assistant`, responsive CSS |
| Live status messages (Uploading → Reading → Finding → Checking prices → Preparing) | [orchestrator.py](backend/app/pipeline/orchestrator.py) `STAGES`, streamed as NDJSON |
| Checkbox forms **and** handwriting | two extraction paths behind [providers/](backend/app/providers/); mock scripts both |
| Extract **only requested** tests; ignore diagnosis | `EXTRACTION_INSTRUCTIONS` + `diagnosis_text` captured, never used |
| Synonyms / abbreviations, one-row-many-tests, packages, categories | [canonicalize.py](backend/app/pipeline/canonicalize.py), [rules.py](backend/app/pipeline/rules.py), [data/](backend/app/data/) |
| Price list (official + alternative names); never invent a price | [catalog.py](backend/app/knowledge/catalog.py), [match_prices.py](backend/app/pipeline/match_prices.py) |
| **Do not guess** — ask for better image / confirm / human review | [confidence.py](backend/app/pipeline/confidence.py) gate → accept / confirm / reject |
| ≥97% accuracy, measured separately | [eval/evaluate.py](backend/app/eval/evaluate.py) |
| Replaceable AI provider (OpenAI / Gemini / Claude) | [providers/base.py](backend/app/providers/base.py) + [factory.py](backend/app/providers/factory.py) |
| Self-hostable, Docker, client-owned accounts, GDPR | [Dockerfile](backend/Dockerfile), [docker-compose.yml](docker-compose.yml), [docs/DATA_FLOW.md](docs/DATA_FLOW.md) |

---

## Architecture

```
Upload ─▶ preprocess ─▶ provider.extract (classify + read)
                              │  (mock | Claude | OpenAI | Gemini)
                              ▼
             canonicalize ─▶ clinic rules ─▶ confidence gate ─▶ price match
                              │
                              ▼
              AssistantResult ─▶ NDJSON stream ─▶ embedded widget
```

- **Backend:** Python + FastAPI. Uploads processed **in memory** — nothing
  written to disk (secure temp handling / auto-deletion satisfied trivially).
- **Frontend:** dependency-free HTML/CSS/JS widget, no build step. Swap for a
  React web-component in the full build if desired (plan Phase 6).
- **AI:** provider abstraction; v1 uses one provider behind the interface.

Optional deps degrade gracefully: without **Pillow** preprocessing is skipped;
without **anthropic** only `AI_PROVIDER=mock` runs; **PyMuPDF** (`pip install
pymupdf`) enables PDF rasterization.

---

## Layout

```
backend/
  app/
    main.py                 FastAPI app, /api/analyze NDJSON stream, static
    config.py  models.py    settings + Pydantic domain models
    providers/              base interface + mock / anthropic / openai / gemini
    pipeline/               preprocess · canonicalize · rules · confidence · match · orchestrator
    knowledge/catalog.py    price list + accent-tolerant lookup index
    data/                   price_list.sample.csv · synonyms · rules · mock_extractions
    eval/                   ground_truth + evaluate.py (accuracy report)
  static/                   index.html · widget.js · widget.css
docs/DATA_FLOW.md           end-to-end data flow (for the lawyer's GDPR review)
samples/                    put real anonymized referral images here (git-ignored)
WORKPLAN.md                 full plan (pilot + full build) with done-status
```

See [docs/DATA_FLOW.md](docs/DATA_FLOW.md) for the complete data flow and the
open questions the client must answer to move from scaffold to measured pilot.
