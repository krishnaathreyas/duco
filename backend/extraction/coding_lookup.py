from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from rapidfuzz import fuzz

from backend.config.settings import get_settings


class VerifiedMedicalCodingLookup:
    """
    Deterministic coding reference tool backed by medical_codes.json.
    Prevents LLMs from hallucinating authoritative ICD-10 or CPT codes.
    """

    def __init__(self, codes_path: str | None = None):
        settings = get_settings()
        path = Path(codes_path or settings.medical_codes_path)
        with path.open("r", encoding="utf-8") as f:
            self.data = json.load(f)

    def lookup_icd10(self, clinical_phrases: list[str]) -> list[dict[str, Any]]:
        matches: dict[str, dict[str, Any]] = {}
        joined = " ".join(clinical_phrases).lower()
        for entry in self.data.get("icd10", []):
            best_score = 0
            matched_kw = None
            for kw in entry.get("keywords", []):
                kw_lower = kw.lower()
                if kw_lower in joined:
                    best_score = 100
                    matched_kw = kw
                    break
                for phrase in clinical_phrases:
                    score = fuzz.partial_ratio(kw_lower, phrase.lower())
                    if score > best_score:
                        best_score = score
                        matched_kw = kw
            if best_score >= 78:
                matches[entry["code"]] = {
                    "code": entry["code"],
                    "system": "ICD-10-CM",
                    "description": entry["description"],
                    "match_confidence": round(best_score / 100.0, 2),
                    "matched_evidence": matched_kw,
                    "is_inferred": True,
                    "requires_verification": True,
                }
        return list(matches.values())

    def lookup_cpt(self, procedure_phrases: list[str]) -> list[dict[str, Any]]:
        matches: dict[str, dict[str, Any]] = {}
        joined = " ".join(procedure_phrases).lower()
        for entry in self.data.get("cpt", []):
            best_score = 0
            matched_kw = None
            for kw in entry.get("keywords", []):
                kw_lower = kw.lower()
                if kw_lower in joined:
                    best_score = 100
                    matched_kw = kw
                    break
                for phrase in procedure_phrases:
                    score = fuzz.partial_ratio(kw_lower, phrase.lower())
                    if score > best_score:
                        best_score = score
                        matched_kw = kw
            if best_score >= 78:
                matches[entry["code"]] = {
                    "code": entry["code"],
                    "system": "CPT",
                    "description": entry["description"],
                    "service_type": entry.get("service_type", "INPATIENT_SURGERY"),
                    "match_confidence": round(best_score / 100.0, 2),
                    "matched_evidence": matched_kw,
                    "is_inferred": True,
                    "requires_verification": True,
                }
        return list(matches.values())

    def validate_cpt_code(self, code: str) -> dict[str, Any] | None:
        for entry in self.data.get("cpt", []):
            if entry["code"] == code.strip():
                return entry
        return None
