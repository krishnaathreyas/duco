from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.config.settings import get_settings
from backend.db.database import get_db
from backend.db.models import GeneratedDocument

router = APIRouter(prefix="/api/cases", tags=["Document & Audio Delivery"])

ALLOWED_AUDIO_SCOPES = {"aarav", "priya", "household"}


def _validate_safe_path(file_path_str: str, allowed_root: str) -> Path:
    root = Path(allowed_root).resolve()
    target = Path(file_path_str).resolve()
    if not target.is_relative_to(root):
        raise HTTPException(status_code=403, detail="Access denied: invalid file path")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Requested file not found")
    return target


@router.get("/{case_id}/documents/{doc_id}/download")
def download_generated_document(
    case_id: str,
    doc_id: str,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    doc = (
        db.query(GeneratedDocument)
        .filter(GeneratedDocument.id == doc_id, GeneratedDocument.case_id == case_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    safe_path = _validate_safe_path(doc.file_path, settings.reports_dir)
    return FileResponse(
        path=str(safe_path),
        media_type=doc.mime_type,
        filename=safe_path.name,
    )


@router.get("/{case_id}/documents/{doc_id}/preview")
def preview_generated_document(
    case_id: str,
    doc_id: str,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    doc = (
        db.query(GeneratedDocument)
        .filter(GeneratedDocument.id == doc_id, GeneratedDocument.case_id == case_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    safe_path = _validate_safe_path(doc.file_path, settings.reports_dir)
    return FileResponse(
        path=str(safe_path),
        media_type=doc.mime_type,
        headers={"Content-Disposition": f"inline; filename={safe_path.name}"},
    )


@router.get("/{case_id}/audio/{scope}")
def stream_audio_briefing(case_id: str, scope: str):
    if scope not in ALLOWED_AUDIO_SCOPES:
        raise HTTPException(status_code=400, detail="Invalid audio briefing scope")
    settings = get_settings()
    audio_path = Path(settings.audio_dir) / case_id / f"briefing_{scope}.wav"
    safe_path = _validate_safe_path(str(audio_path), settings.audio_dir)
    return FileResponse(
        path=str(safe_path),
        media_type="audio/wav",
        filename=safe_path.name,
    )
