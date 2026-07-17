# Data Flow & GDPR Notes

This document describes exactly what happens to an uploaded referral document, so
the client's lawyer can complete the data-protection review (the brief requires
the developer to "clearly explain the complete data flow"). It reflects the
**pilot scaffold**; production hardening items are called out as TODO.

## End-to-end flow

```
1. User uploads image/PDF in the embedded widget (browser)
        │  multipart/form-data, HTTPS in production
        ▼
2. FastAPI /api/analyze reads the bytes INTO MEMORY (no disk write)
        │
        ▼
3. preprocess: validate type/size, honor EXIF rotation, autocontrast, resize
        │  (Pillow, in memory)
        ▼
4. provider.extract(image):
     • mock      → scripted, fully local, no network
     • anthropic → base64 image sent to Anthropic API (client-owned key)
     • openai/gemini → (stub) equivalent provider call
        │  returns JSON: requested tests + confidence + diagnosis_text
        ▼
5. canonicalize → clinic rules → confidence gate → price match (all local,
   against the bundled CSV / later the client's Google Sheet)
        │
        ▼
6. Result streamed back to the widget as NDJSON. Request bytes are released
   (garbage-collected) when the response ends. Nothing is persisted.
```

## What is / isn't stored

| Data | Stored? | Notes |
|---|---|---|
| Uploaded image bytes | **No** | Held in memory for one request, then GC'd. No temp file is written. |
| Extracted test names | **No** | Returned to the browser; not persisted server-side. |
| Diagnosis text | **No** | Captured into `diagnosis_text` for the rule engine (to *exclude* it), never stored or used to create tests. |
| Application logs | Metadata only | Byte size + stage transitions. **No file contents, test names, or diagnosis** are logged (PII-free logs). |
| Price list | Yes (reference data) | Non-personal; the client's own catalog. |

## Where personal data can leave the system

- **AI provider call** (step 4) is the only egress of document content. With
  `AI_PROVIDER=anthropic`, the image is sent to the Anthropic API under the
  **client's own account/key**. Choose a provider/region compatible with EU/GDPR
  data-residency requirements; the modular provider layer makes this swappable.
- With `AI_PROVIDER=mock` there is **no network egress** — everything is local.

## Ownership & self-hosting

- Runs self-hosted (Docker). Source lives in the **client's GitHub**.
- All service accounts (AI provider, Google Sheets, Gmail) are **owned and paid
  by the client**; keys are supplied via env / mounted secrets, never committed.
- No hidden monthly dependency on the developer.

## Production hardening — TODO (full build, Phase 11)

- [ ] TLS termination + HTTPS-only.
- [ ] Access control (RBAC) + audit logging for staff-facing review actions.
- [ ] If a disk-backed temp path is ever introduced (e.g. for PDF rasterization
      at scale), enforce the `TEMP_UPLOAD_TTL_SECONDS` auto-deletion sweeper.
- [ ] Log redaction verified end-to-end; structured logging.
- [ ] Data-processing agreement with the chosen AI provider; confirm EU region.
- [ ] Retention policy for any human-review queue (out of scope for the pilot,
      which persists nothing).

## Open questions for the client (unblock the measured pilot)

1. Live Google Sheets price-list structure + a sample/live copy.
2. Real Hungarian synonym / abbreviation dictionary.
3. Clinic-specific rules: package definitions, category expansions, diagnosis-exclusion list.
4. Labeled dev samples **and** the held-out unseen test set + expected results.
5. Expected daily document volume (sizing).
6. Data-residency constraint on the AI provider (EU-only?).
7. Which AI provider for v1 production.
