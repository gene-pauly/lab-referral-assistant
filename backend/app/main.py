"""FastAPI application — embedded web assistant backend.

Endpoints:
  GET  /                      → the embeddable widget (demo host page)
  GET  /widget.js|.css        → widget assets
  GET  /api/health            → liveness + active provider
  POST /api/analyze           → upload a referral image; streams NDJSON live
                                status events, then the final result

Security posture (Phase 11):
  • Uploads are processed IN MEMORY and never written to disk → nothing to leak
    or delete. (A temp-file path with TTL auto-deletion is the alternative when
    a rasterizer needs disk; documented in preprocess.py.)
  • Logs record stage transitions and byte sizes only — never file contents,
    extracted test names, or the diagnosis field (no PII in logs).
"""
from __future__ import annotations

import json
import logging
import time

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import STATIC_DIR, settings
from .pipeline import orchestrator
from .pipeline.preprocess import UploadError, prepare

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("lab-referral")

app = FastAPI(title="Hungarian Lab-Referral AI Assistant", version="0.1.0")

# Small inter-stage delay so the live status is legible in the demo (mock is instant).
_DEMO_STAGE_DELAY = 0.35 if settings.provider == "mock" else 0.0


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "provider": settings.provider,
        "price_source": settings.price_source,
        "confidence_gate": {
            "accept": settings.confidence_accept,
            "confirm": settings.confidence_confirm,
        },
    }


def _ndjson(obj: dict) -> bytes:
    return (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)) -> StreamingResponse:
    data = await file.read()          # in-memory only
    content_type = file.content_type or ""
    filename = file.filename or ""
    log.info("analyze: %s bytes, type=%s", len(data), content_type)  # no content logged

    def event_stream():
        try:
            prepared = prepare(data, content_type, filename)
        except UploadError as e:
            yield _ndjson({"type": "error", "message": str(e)})
            return
        except Exception:  # pragma: no cover
            log.exception("preprocess failed")
            yield _ndjson({"type": "error", "message": "Feldolgozási hiba · Processing error."})
            return

        try:
            for stage, payload in orchestrator.run(prepared, filename):
                if stage == "result":
                    yield _ndjson({"type": "result", "result": payload.model_dump()})
                else:
                    yield _ndjson({"type": "stage", "key": stage, "message": payload})
                    if _DEMO_STAGE_DELAY:
                        time.sleep(_DEMO_STAGE_DELAY)
        except Exception:  # pragma: no cover
            log.exception("pipeline failed")
            yield _ndjson({"type": "error", "message": "Elemzési hiba · Analysis error."})
        # `data` is held only for this request and is GC'd when the stream ends;
        # nothing is written to disk (see module docstring).

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


# Static assets (widget.js / widget.css and the demo host page).
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/widget.js")
def widget_js() -> FileResponse:
    return FileResponse(STATIC_DIR / "widget.js", media_type="application/javascript")


@app.get("/widget.css")
def widget_css() -> FileResponse:
    return FileResponse(STATIC_DIR / "widget.css", media_type="text/css")


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
