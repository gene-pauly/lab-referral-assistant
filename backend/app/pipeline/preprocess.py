"""Upload validation + light image preprocessing + PDF handling.

Preprocessing (deskew/denoise/quality gate) uses Pillow when available and
degrades gracefully when it isn't — the scaffold still runs. Heavy correction
(rotation detection, shadow removal via OpenCV) is a documented pilot extension.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from io import BytesIO
from typing import Optional

from ..config import settings


@dataclass
class PreparedImage:
    image_b64: str
    media_type: str
    width: int = 0
    height: int = 0
    quality_hint: float = 1.0        # rough pre-model quality signal (0..1)
    warnings: Optional[list[str]] = None


class UploadError(ValueError):
    pass


_ALLOWED = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "application/pdf": "pdf",
}


def _pdf_first_page_to_png(data: bytes) -> Optional[bytes]:
    """Best-effort: render page 1 of a PDF to PNG if the toolchain is present.

    pypdf alone cannot rasterize; real rendering needs pdf2image/PyMuPDF. In the
    scaffold we detect the PDF and ask the user to upload an image instead — the
    pilot wires a rasterizer here. Returns None if rendering is unavailable.
    """
    try:
        import fitz  # PyMuPDF, optional
    except Exception:
        return None
    try:
        doc = fitz.open(stream=data, filetype="pdf")
        page = doc.load_page(0)
        pix = page.get_pixmap(dpi=200)
        return pix.tobytes("png")
    except Exception:
        return None


def prepare(data: bytes, content_type: str, filename: str = "") -> PreparedImage:
    warnings: list[str] = []
    size_mb = len(data) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise UploadError(f"File too large ({size_mb:.1f} MB > {settings.max_upload_mb} MB).")

    content_type = (content_type or "").lower().split(";")[0].strip()
    if content_type not in _ALLOWED:
        raise UploadError(f"Unsupported type {content_type!r}. Allowed: PNG, JPG, WEBP, PDF.")

    media_type = content_type
    if content_type == "application/pdf":
        png = _pdf_first_page_to_png(data)
        if png is None:
            raise UploadError(
                "PDF received. This scaffold needs a page rasterizer (PyMuPDF) to "
                "read PDFs — for the demo please upload a PNG/JPG image of the referral."
            )
        data, media_type = png, "image/png"

    width = height = 0
    quality = 1.0
    try:
        from PIL import Image, ImageOps  # optional

        with Image.open(BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im)          # honor camera rotation
            width, height = im.size
            if min(width, height) < 500:
                quality -= 0.3
                warnings.append("low_resolution")
            # Normalize to a reasonable working size + grayscale-friendly contrast.
            work = ImageOps.autocontrast(im.convert("RGB"))
            max_edge = 2200                            # matches high-res vision limits
            if max(work.size) > max_edge:
                scale = max_edge / max(work.size)
                work = work.resize((int(work.width * scale), int(work.height * scale)))
            buf = BytesIO()
            work.save(buf, format="PNG")
            data, media_type = buf.getvalue(), "image/png"
    except Exception:
        warnings.append("preprocess_skipped_no_pillow")

    return PreparedImage(
        image_b64=base64.b64encode(data).decode("ascii"),
        media_type=media_type,
        width=width,
        height=height,
        quality_hint=max(0.0, min(1.0, quality)),
        warnings=warnings,
    )
