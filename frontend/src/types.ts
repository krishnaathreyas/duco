export interface CandidateCode {
  code: string;
  system: string;
  description: string;
  match_confidence?: number;
  matched_evidence?: string;
  is_inferred: boolean;
  requires_verification: boolean;
}

export interface ExtractedDocument {
  document_id: string;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  is_synthetic_fixture: boolean;
  document_type: string | null;
  patient_id: string | null;
  medical_event: string | null;
  classification_confidence: number | null;
  extracted: {
    raw_text: string;
    structured: {
      patient: string | null;
      patient_id: string | null;
      document_type: string;
      medical_event: string;
      date_of_service: string | null;
      findings: string[];
      procedures: Array<{
        cpt_code: string;
        description: string;
        estimated_cost: string;
        is_inferred?: boolean;
      }>;
      extracted_codes: string[];
      inferred_candidate_codes: {
        icd10: CandidateCode[];
        cpt: CandidateCode[];
      };
      financial_summary: Record<string, any>;
      missing_fields: string[];
      discrepancies: string[];
      confidence: number;
      requires_human_review: boolean;
      review_reasons: string[];
      source_references: Array<{ filename: string; page: number; excerpt: string }>;
      is_synthetic_fixture: boolean;
      extraction_method: string;
      manually_corrected?: boolean;
    };
    manual_overrides?: Record<string, any>;
    extraction_method: string;
    confidence: number;
    requires_human_review: boolean;
  } | null;
}

export interface TraceEvent {
  id?: number;
  agent_name: string;
  node_name: string;
  status: string;
  tool_called?: string;
  input_summary?: string;
  output_summary?: string;
  decision?: string;
  validation_status?: string;
  retry_count: number;
  error_message?: string | null;
  timestamp?: string;
}

export interface EOBSummary {
  eob_id: string;
  policy_id: string;
  insurer_id: string;
  billed_amount: string;
  allowed_amount: string;
  excluded_amount: string;
  contractual_writeoff: string;
  deductible_applied: string;
  copayment_applied: string;
  coinsurance_applied: string;
  primary_payment?: string;
  secondary_payment?: string;
  deductible_credit_applied?: string;
  cob_cap_applied?: string;
  patient_responsibility: string;
  remaining_annual_benefit: string;
  adjustment_reasons: string[];
}

export interface Settlement {
  patient_key: string;
  patient_name: string;
  medical_event: string;
  claim_id?: string;
  primary_policy_id: string;
  secondary_policy_id: string;
  billed_amount: string;
  eligible_expense: string;
  contractual_writeoff: string;
  excluded_amount: string;
  primary_eob: EOBSummary;
  secondary_eob: EOBSummary;
  baseline_patient_liability: string;
  dual_patient_liability: string;
  patient_savings: string;
  savings_explanation: string;
  accounting_equation_valid: boolean;
  accounting_equation_check: Record<string, string>;
  alternative_scenarios: Array<{
    scenario_label: string;
    rollover_rule: string;
    cob_method: string;
    primary_payment: string;
    secondary_payment: string;
    patient_responsibility: string;
    savings_vs_baseline: string;
    permissible: boolean;
    note: string;
  }>;
  explain_my_bill: Array<{
    item_key: string;
    label: string;
    amount: string;
    formula: string;
    plain_language_explanation: string;
    source_policy_id?: string;
  }>;
}

export interface GeneratedDocItem {
  id: string;
  doc_category: string;
  title: string;
  patient_key?: string;
  insurer_id?: string;
  mime_type: string;
  is_draft: boolean;
  download_url: string;
  preview_url: string;
}

export interface AudioBriefingItem {
  scope: string;
  transcript: string;
  audio_url: string | null;
  audio_generated: boolean;
  provider: string;
  fallback_mode: string;
}

export interface CoverageScore {
  overall_score: number;
  label: string;
  disclaimer: string;
  components: Array<{
    key: string;
    label: string;
    score: number;
    weight: number;
  }>;
}

export interface ReadinessItem {
  id: string;
  severity: string;
  title: string;
  status: string;
  detail: string;
}

export interface CaseData {
  case_id: string;
  title: string;
  scenario_id: string;
  status: string;
  user_query: string;
  requires_human_review: boolean;
  human_review_resolved: boolean;
  documents: ExtractedDocument[];
  patients: Array<{
    patient_key: string;
    full_name: string;
    primary_policy_id: string;
    secondary_policy_id: string;
    cob_rationale: string;
  }>;
  settlements: Settlement[];
  trace_events: TraceEvent[];
  generated_documents: GeneratedDocItem[];
  human_review_actions: Array<{
    id: number;
    checkpoint_type: string;
    action: string;
    reviewer_note: string;
    corrections?: Record<string, any>;
    timestamp?: string;
  }>;
  cob_decisions: Record<string, any>;
  eligibility_results: Record<string, any>;
  preauth_records: Array<any>;
  audio_briefings: Record<string, AudioBriefingItem>;
  evidence_trail: Array<{
    decision_id: string;
    category: string;
    statement: string;
    evidence_links: string[];
  }>;
  conflicts_detected: string[];
  missing_info_flags: string[];
  pending_primary_eob: boolean;
  human_review_reasons: string[];
  coverage_score: CoverageScore | null;
  readiness_checklist: ReadinessItem[];
}

export interface ScenarioPreset {
  scenario_id: string;
  name: string;
  description: string;
}
