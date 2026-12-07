from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from backend.db.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CaseRun(Base):
    __tablename__ = "case_runs"

    id = Column(String(64), primary_key=True)
    title = Column(String(255), nullable=False, default="Dual Insurance Coordination Case")
    scenario_id = Column(String(128), nullable=False, default="default_mumbai_dual")
    status = Column(String(64), nullable=False, default="CREATED")
    user_query = Column(Text, nullable=True)
    requires_human_review = Column(Boolean, nullable=False, default=False)
    human_review_resolved = Column(Boolean, nullable=False, default=False)
    workflow_state_json = Column(JSON, nullable=True)
    coverage_score_json = Column(JSON, nullable=True)
    readiness_checklist_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    patients = relationship("Patient", back_populates="case_run", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="case_run", cascade="all, delete-orphan")
    claims = relationship("Claim", back_populates="case_run", cascade="all, delete-orphan")
    agent_executions = relationship("AgentExecution", back_populates="case_run", cascade="all, delete-orphan")
    financial_calculations = relationship("FinancialCalculation", back_populates="case_run", cascade="all, delete-orphan")
    generated_documents = relationship("GeneratedDocument", back_populates="case_run", cascade="all, delete-orphan")
    human_review_actions = relationship("HumanReviewAction", back_populates="case_run", cascade="all, delete-orphan")


class Patient(Base):
    __tablename__ = "patients"

    id = Column(String(64), primary_key=True)
    case_id = Column(String(64), ForeignKey("case_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_key = Column(String(64), nullable=False)
    full_name = Column(String(255), nullable=False)
    dob = Column(String(32), nullable=True)
    relationship_role = Column(String(64), nullable=True)
    primary_policy_id = Column(String(64), nullable=True)
    secondary_policy_id = Column(String(64), nullable=True)
    cob_rationale = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case_run = relationship("CaseRun", back_populates="patients")
    claims = relationship("Claim", back_populates="patient", cascade="all, delete-orphan")


class Policy(Base):
    __tablename__ = "policies"

    policy_id = Column(String(64), primary_key=True)
    insurer_id = Column(String(64), nullable=False)
    insurer_name = Column(String(255), nullable=False)
    plan_name = Column(String(255), nullable=False)
    is_mock = Column(Boolean, nullable=False, default=True)
    config_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(64), primary_key=True)
    case_id = Column(String(64), ForeignKey("case_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_path = Column(String(512), nullable=False)
    file_type = Column(String(32), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    is_synthetic_fixture = Column(Boolean, nullable=False, default=False)
    document_type = Column(String(64), nullable=True)
    patient_id = Column(String(64), nullable=True)
    medical_event = Column(String(255), nullable=True)
    classification_confidence = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case_run = relationship("CaseRun", back_populates="documents")
    extracted_data = relationship("ExtractedData", back_populates="document", cascade="all, delete-orphan", uselist=False)


class ExtractedData(Base):
    __tablename__ = "extracted_data"

    id = Column(String(64), primary_key=True)
    document_id = Column(String(64), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, unique=True)
    raw_text = Column(Text, nullable=True)
    structured_json = Column(JSON, nullable=False)
    inferred_fields_json = Column(JSON, nullable=True)
    missing_fields_json = Column(JSON, nullable=True)
    discrepancies_json = Column(JSON, nullable=True)
    manual_overrides_json = Column(JSON, nullable=True)
    extraction_method = Column(String(64), nullable=False)
    confidence = Column(Float, nullable=False, default=0.0)
    requires_human_review = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    document = relationship("Document", back_populates="extracted_data")


class Claim(Base):
    __tablename__ = "claims"

    claim_id = Column(String(64), primary_key=True)
    case_id = Column(String(64), ForeignKey("case_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = Column(String(64), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    medical_event = Column(String(255), nullable=False)
    service_type = Column(String(64), nullable=False)
    primary_policy_id = Column(String(64), nullable=False)
    secondary_policy_id = Column(String(64), nullable=True)
    status = Column(String(64), nullable=False, default="SUBMITTED")
    preauth_primary_status = Column(String(64), nullable=True)
    preauth_secondary_status = Column(String(64), nullable=True)
    billed_amount = Column(Numeric(14, 2), nullable=False, default=0)
    allowed_amount = Column(Numeric(14, 2), nullable=False, default=0)
    primary_payment = Column(Numeric(14, 2), nullable=False, default=0)
    secondary_payment = Column(Numeric(14, 2), nullable=False, default=0)
    patient_responsibility = Column(Numeric(14, 2), nullable=False, default=0)
    claim_payload_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    case_run = relationship("CaseRun", back_populates="claims")
    patient = relationship("Patient", back_populates="claims")
    eobs = relationship("EOBRecord", back_populates="claim", cascade="all, delete-orphan")


class EOBRecord(Base):
    __tablename__ = "eobs"

    eob_id = Column(String(64), primary_key=True)
    claim_id = Column(String(64), ForeignKey("claims.claim_id", ondelete="CASCADE"), nullable=False, index=True)
    insurer_id = Column(String(64), nullable=False)
    policy_id = Column(String(64), nullable=False)
    adjudication_order = Column(String(32), nullable=False)  # PRIMARY or SECONDARY
    billed_amount = Column(Numeric(14, 2), nullable=False)
    allowed_amount = Column(Numeric(14, 2), nullable=False)
    excluded_amount = Column(Numeric(14, 2), nullable=False)
    deductible_applied = Column(Numeric(14, 2), nullable=False)
    coinsurance_applied = Column(Numeric(14, 2), nullable=False)
    copayment_applied = Column(Numeric(14, 2), nullable=False, default=0)
    insurer_payment = Column(Numeric(14, 2), nullable=False)
    patient_responsibility = Column(Numeric(14, 2), nullable=False)
    adjustment_reasons_json = Column(JSON, nullable=False)
    raw_eob_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    claim = relationship("Claim", back_populates="eobs")


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_id = Column(String(64), ForeignKey("case_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name = Column(String(64), nullable=False)
    node_name = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False)
    tool_called = Column(String(128), nullable=True)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    decision = Column(Text, nullable=True)
    validation_status = Column(String(64), nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case_run = relationship("CaseRun", back_populates="agent_executions")


class FinancialCalculation(Base):
    __tablename__ = "financial_calculations"

    id = Column(String(64), primary_key=True)
    case_id = Column(String(64), ForeignKey("case_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_key = Column(String(64), nullable=False)
    claim_id = Column(String(64), nullable=True)
    baseline_patient_liability = Column(Numeric(14, 2), nullable=False)
    dual_patient_liability = Column(Numeric(14, 2), nullable=False)
    patient_savings = Column(Numeric(14, 2), nullable=False)
    accounting_equation_valid = Column(Boolean, nullable=False)
    calculation_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case_run = relationship("CaseRun", back_populates="financial_calculations")


class GeneratedDocument(Base):
    __tablename__ = "generated_documents"

    id = Column(String(64), primary_key=True)
    case_id = Column(String(64), ForeignKey("case_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_category = Column(String(64), nullable=False)
    title = Column(String(255), nullable=False)
    patient_key = Column(String(64), nullable=True)
    insurer_id = Column(String(64), nullable=True)
    file_path = Column(String(512), nullable=False)
    mime_type = Column(String(64), nullable=False)
    is_draft = Column(Boolean, nullable=False, default=True)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case_run = relationship("CaseRun", back_populates="generated_documents")


class HumanReviewAction(Base):
    __tablename__ = "human_review_actions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_id = Column(String(64), ForeignKey("case_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    checkpoint_type = Column(String(64), nullable=False)
    action = Column(String(64), nullable=False)  # APPROVED, CORRECTED, REJECTED
    reviewer_note = Column(Text, nullable=True)
    corrections_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case_run = relationship("CaseRun", back_populates="human_review_actions")
