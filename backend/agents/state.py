from __future__ import annotations

from typing import Any, Optional, TypedDict


class WorkflowState(TypedDict, total=False):
    case_id: str
    scenario_id: str
    user_query: str
    strict_human_review: bool
    human_review_approved: bool
    manual_overrides: dict[str, Any]

    # Documents & Extractions
    input_files: list[dict[str, Any]]
    extracted_documents: list[dict[str, Any]]
    coding_lookup_needed: bool
    coding_lookup_completed: bool

    # Intake & Patient Identification
    patients: list[dict[str, Any]]
    medical_events: list[dict[str, Any]]
    conflicts_detected: list[str]
    missing_info_flags: list[str]

    # COB & Eligibility
    eligibility_results: dict[str, Any]
    cob_decisions: dict[str, Any]
    adjudication_instructions: list[dict[str, Any]]

    # Financial & EOBs
    primary_eobs: dict[str, Any]
    secondary_eobs: dict[str, Any]
    settlements: list[dict[str, Any]]
    pending_primary_eob: bool
    retry_counts: dict[str, int]
    max_retries: int

    # Pre-Authorization & Reporting
    preauth_records: list[dict[str, Any]]
    generated_documents: list[dict[str, Any]]
    audio_briefings: dict[str, Any]
    coverage_score: dict[str, Any]
    readiness_checklist: list[dict[str, Any]]
    evidence_trail: list[dict[str, Any]]

    # Supervisor & Execution Trace
    status: str
    next_route: str
    requires_human_review: bool
    human_review_reasons: list[str]
    validation_errors: list[str]
    trace_events: list[dict[str, Any]]
