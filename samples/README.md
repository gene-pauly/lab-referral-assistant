# Sample documents

Put the client's anonymized referral images here for testing against a **real**
provider (`AI_PROVIDER=anthropic`). Two archetypes, matching the attached samples:

- **`sample_form.png`** — a SYNLAB-style checkbox referral grid.
- **`sample_note.png`** — a handwritten free-text request (e.g. *"Kérem nevezett
  gyermek Cöliákia HLA vizsgálatát!"*).

⚠️ **Real patient documents are patient data.** They are git-ignored here
(`.gitignore` excludes image/pdf files in this folder). Do not commit them.

The **mock** provider (`AI_PROVIDER=mock`, the default) does not need these
files — it returns scripted extractions so the demo runs offline. Filenames
containing `form`/`synlab` route to the form demo; `note`/`hand`/`hla` route to
the handwritten demo.
