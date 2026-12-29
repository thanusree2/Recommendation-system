"""PDF text extraction with a graceful Tesseract OCR fallback.

* Text-based PDFs are read directly (no OCR, fast, high confidence).
* Scanned PDFs and images are OCR'd only when Tesseract is installed.
* If OCR is unavailable we return a clear ``ocr_unavailable`` error instead of
  crashing, so the upload still succeeds and the user can see the reason.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.logging import get_logger

logger = get_logger(__name__)

MIN_PDF_TEXT_CHARS = 20


@dataclass
class ExtractionResult:
    text: str
    used_ocr: bool
    error: str | None = None


@lru_cache
def tesseract_available() -> bool:
    try:
        import pytesseract
    except ImportError:
        return False

    from app.core.config import get_settings

    configured = get_settings().tesseract_cmd
    if configured:
        pytesseract.pytesseract.tesseract_cmd = configured
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:  # noqa: BLE001 - TesseractNotFoundError etc.
        return False


def _ocr_image_bytes(data: bytes) -> str:
    import pytesseract
    from PIL import Image, ImageOps

    image = Image.open(io.BytesIO(data))
    image = ImageOps.exif_transpose(image)
    return pytesseract.image_to_string(image)


def _extract_pdf(path: Path) -> ExtractionResult:
    import fitz  # PyMuPDF

    with fitz.open(path) as document:
        text = "\n".join(page.get_text("text") for page in document).strip()
        if len(text) >= MIN_PDF_TEXT_CHARS:
            return ExtractionResult(text=text, used_ocr=False)

        if not tesseract_available():
            return ExtractionResult(
                text=text,
                used_ocr=False,
                error="ocr_unavailable: this PDF has little embedded text and "
                "Tesseract OCR is not installed on the server.",
            )

        try:
            chunks: list[str] = []
            for page in document:
                pixmap = page.get_pixmap(dpi=200)
                chunks.append(_ocr_image_bytes(pixmap.tobytes("png")))
            ocr_text = "\n".join(chunks).strip()
            return ExtractionResult(text=ocr_text or text, used_ocr=True)
        except Exception as exc:  # noqa: BLE001
            logger.warning("PDF OCR failed: %s", exc)
            return ExtractionResult(text=text, used_ocr=True, error=f"ocr_failed: {exc}")


def _extract_image(path: Path) -> ExtractionResult:
    if not tesseract_available():
        return ExtractionResult(
            text="",
            used_ocr=False,
            error="ocr_unavailable: Tesseract OCR is not installed on the server.",
        )
    try:
        return ExtractionResult(text=_ocr_image_bytes(path.read_bytes()), used_ocr=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Image OCR failed: %s", exc)
        return ExtractionResult(text="", used_ocr=True, error=f"ocr_failed: {exc}")


def extract_text(path: Path, mime_type: str) -> ExtractionResult:
    try:
        if mime_type == "application/pdf":
            return _extract_pdf(path)
        return _extract_image(path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Text extraction failed for %s: %s", path, exc)
        return ExtractionResult(text="", used_ocr=False, error=f"extraction_failed: {exc}")
