from __future__ import annotations

from pathlib import Path
from typing import Any
import fitz  # PyMuPDF

from backend.extraction.ocr import extract_text_from_image


def extract_text_from_pdf(pdf_path: Path) -> dict[str, Any]:
    """
    Extract text page-by-page from a PDF using PyMuPDF.
    Falls back to rendering pages and running OCR if a page has no embedded text layer.
    """
    doc = fitz.open(str(pdf_path))
    pages: list[dict[str, Any]] = []
    full_chunks: list[str] = []
    method = "pymupdf_text"
    ocr_used = False

    try:
        for idx, page in enumerate(doc):
            page_num = idx + 1
            text = (page.get_text("text") or "").strip()
            if not text:
                # Scanned PDF page fallback via rendered PNG + OCR
                pix = page.get_pixmap(dpi=200)
                tmp_img = pdf_path.parent / f".tmp_{pdf_path.stem}_p{page_num}.png"
                try:
                    pix.save(str(tmp_img))
                    ocr_res = extract_text_from_image(tmp_img)
                    text = ocr_res["text"].strip()
                    ocr_used = True
                finally:
                    if tmp_img.exists():
                        tmp_img.unlink()
            pages.append({"page": page_num, "text": text})
            if text:
                full_chunks.append(f"[Page {page_num}]\n{text}")
    finally:
        doc.close()

    if ocr_used:
        method = "pymupdf_with_ocr_fallback"

    combined_text = "\n\n".join(full_chunks)
    return {
        "text": combined_text,
        "pages": pages,
        "page_count": len(pages),
        "method": method,
        "confidence": 0.96 if combined_text and not ocr_used else (0.85 if combined_text else 0.0),
    }
