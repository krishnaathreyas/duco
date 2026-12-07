# Database Schema

DuCO-Agent uses SQLAlchemy 2.0 ORM (`backend/db/models.py`) supporting SQLite locally and PostgreSQL/Supabase via `DATABASE_URL`.

## Tables & Relationships
- `case_runs` (`id` PK, `title`, `scenario_id`, `status`, `user_query`, `requires_human_review`, `human_review_resolved`, `workflow_state_json`, `coverage_score_json`, `readiness_checklist_json`, timestamps)
- `patients` (`id` PK, `case_id` FK -> `case_runs.id`, `patient_key`, `full_name`, `primary_policy_id`, `secondary_policy_id`, `cob_rationale`)
- `policies` (`policy_id` PK, `insurer_id`, `insurer_name`, `plan_name`, `is_mock`, `config_json`)
- `documents` (`id` PK, `case_id` FK, `original_filename`, `stored_path`, `file_type`, `file_size_bytes`, `sha256_hash`, `is_synthetic_fixture`, `document_type`, `patient_id`, `medical_event`, `classification_confidence`)
- `extracted_data` (`id` PK, `document_id` FK -> `documents.id` UNIQUE, `raw_text`, `structured_json`, `inferred_fields_json`, `missing_fields_json`, `discrepancies_json`, `manual_overrides_json`, `extraction_method`, `confidence`, `requires_human_review`)
- `claims` (`claim_id` PK, `case_id` FK, `patient_id` FK -> `patients.id`, `medical_event`, `service_type`, `primary_policy_id`, `secondary_policy_id`, `status`, `billed_amount`, `allowed_amount`, `primary_payment`, `secondary_payment`, `patient_responsibility`, `claim_payload_json`)
- `eobs` (`eob_id` PK, `claim_id` FK -> `claims.id`, `insurer_id`, `policy_id`, `adjudication_order`, `billed_amount`, `allowed_amount`, `excluded_amount`, `deductible_applied`, `coinsurance_applied`, `copayment_applied`, `insurer_payment`, `patient_responsibility`, `adjustment_reasons_json`, `raw_eob_json`)
- `agent_executions` (`id` PK, `case_id` FK, `agent_name`, `node_name`, `status`, `tool_called`, `input_summary`, `output_summary`, `decision`, `validation_status`, `retry_count`, `error_message`, `metadata_json`)
- `financial_calculations` (`id` PK, `case_id` FK, `patient_key`, `claim_id`, `baseline_patient_liability`, `dual_patient_liability`, `patient_savings`, `accounting_equation_valid`, `calculation_json`)
- `generated_documents` (`id` PK, `case_id` FK, `doc_category`, `title`, `patient_key`, `insurer_id`, `file_path`, `mime_type`, `is_draft`, `metadata_json`)
- `human_review_actions` (`id` PK, `case_id` FK, `checkpoint_type`, `action`, `reviewer_note`, `corrections_json`)
