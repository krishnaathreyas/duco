from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Optional

from backend.config.settings import get_settings

_rapid_ocr_instance: Optional[Any] = None


def _get_rapid_ocr():
    global _rapid_ocr_instance
    if _rapid_ocr_instance is None:
        from rapidocr_onnxruntime import RapidOCR
        _rapid_ocr_instance = RapidOCR()
    return _rapid_ocr_instance


def _rapid_ocr_extract(image_path: Path) -> tuple[str, float, str]:
    """Perform cross-platform CPU OCR using PaddleOCR-derived RapidOCR ONNX models."""
    engine = _get_rapid_ocr()
    result, _ = engine(str(image_path))
    if not result:
        return "", 0.0, "rapidocr_paddle_onnx"
    lines: list[str] = []
    confs: list[float] = []
    for item in result:
        if len(item) >= 3:
            lines.append(str(item[1]))
            confs.append(float(item[2]))
    avg_conf = sum(confs) / len(confs) if confs else 0.0
    return "\n".join(lines), round(avg_conf, 3), "rapidocr_paddle_onnx"


def _vision_ocr_macos(image_path: Path) -> tuple[str, float, str]:
    """Perform local OCR using Apple macOS Vision framework when available."""
    import Vision
    from Foundation import NSURL

    file_url = NSURL.fileURLWithPath_(str(image_path.resolve()))
    request_handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(file_url, None)

    recognized_lines: list[str] = []
    confidences: list[float] = []

    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    request.setUsesLanguageCorrection_(True)

    success, error = request_handler.performRequests_error_([request], None)
    if not success or error is not None:
        raise RuntimeError(f"Vision OCR failed: {error}")

    results = request.results() or []
    for observation in results:
        candidates = observation.topCandidates_(1)
        if candidates and len(candidates) > 0:
            top = candidates[0]
            recognized_lines.append(str(top.string()))
            confidences.append(float(top.confidence()))

    avg_conf = sum(confidences) / len(confidences) if confidences else 0.0
    return "\n".join(recognized_lines), round(avg_conf, 3), "macos_vision_ocr"


def _gemini_vision_ocr(image_path: Path, api_key: str, model_name: str) -> tuple[str, float, str]:
    """Optional Gemini multimodal transcription if GEMINI_API_KEY is configured."""
    import google.generativeai as genai

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)
    mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
    raw_bytes = image_path.read_bytes()
    prompt = (
        "Transcribe ALL printed and handwritten text from this medical or billing document verbatim. "
        "Do not invent missing codes or totals. Return plain text preserving lines."
    )
    response = model.generate_content(
        [prompt, {"mime_type": mime, "data": base64.b64encode(raw_bytes).decode("ascii")}]
    )
    text = (response.text or "").strip()
    return text, 0.92 if text else 0.0, "gemini_multimodal_vision"


def extract_text_from_image(image_path: Path) -> dict[str, Any]:
    """
    Extract text from PNG/JPG image using:
    1) Optional Gemini Multimodal Vision (if GEMINI_API_KEY configured)
    2) RapidOCR (PaddleOCR ONNX engine, works offline & cross-platform)
    3) Local macOS Vision OCR fallback
    4) Graceful fallback returning low-confidence diagnostic notice if OCR unavailable.
    """
    settings = get_settings()
    errors: list[str] = []

    if settings.gemini_api_key:
        try:
            text, conf, method = _gemini_vision_ocr(
                image_path, settings.gemini_api_key, settings.gemini_model
            )
            if text:
                return {"text": text, "confidence": conf, "method": method, "errors": errors}
        except Exception as exc:
            errors.append(f"Gemini Vision fallback triggered: {exc}")

    try:
        text, conf, method = _rapid_ocr_extract(image_path)
        if text.strip():
            return {"text": text, "confidence": conf, "method": method, "errors": errors}
        errors.append("RapidOCR returned empty text.")
    except Exception as exc:
        errors.append(f"RapidOCR unavailable: {exc}")

    try:
        text, conf, method = _vision_ocr_macos(image_path)
        if text.strip():
            return {"text": text, "confidence": conf, "method": method, "errors": errors}
        errors.append("macOS Vision OCR returned empty text.")
    except Exception as exc:
        errors.append(f"macOS Vision OCR unavailable: {exc}")

    return {
        "text": "",
        "confidence": 0.0,
        "method": "ocr_unavailable_fallback",
        "errors": errors,
    }
