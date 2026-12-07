import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import App from './App';
import { CaseData } from './types';

const MOCK_CASE: CaseData = {
  case_id: 'CASE-TEST01',
  title: 'Aarav & Priya Sen — Mumbai Dual Coverage',
  scenario_id: 'default_mumbai_dual',
  status: 'COMPLETED_REVIEW_REQUESTED',
  user_query: 'Coordinate dual insurance',
  requires_human_review: true,
  human_review_resolved: false,
  documents: [
    {
      document_id: 'DOC-1',
      original_filename: 'priya_pt_invoice.png',
      file_type: 'png',
      file_size_bytes: 12000,
      sha256_hash: 'abc',
      is_synthetic_fixture: true,
      document_type: 'PT_INVOICE',
      patient_id: 'PAT-PRIYA',
      medical_event: 'Completed Physical Therapy',
      classification_confidence: 0.94,
      extracted: {
        raw_text: 'Unpaid INR 30,000',
        structured: {
          patient: 'Priya Sen',
          patient_id: 'PAT-PRIYA',
          document_type: 'PT_INVOICE',
          medical_event: 'Completed Physical Therapy',
          date_of_service: '2026-11-20',
          findings: ['Chronic lower back pain'],
          procedures: [],
          extracted_codes: [],
          inferred_candidate_codes: {
            icd10: [{ code: 'M54.50', system: 'ICD-10-CM', description: 'Low back pain', is_inferred: true, requires_verification: true }],
            cpt: [{ code: '97161', system: 'CPT', description: 'PT eval', is_inferred: true, requires_verification: true }],
          },
          financial_summary: { invoice_total: '30000.00', payment_status: 'UNPAID' },
          missing_fields: ['Explicit CPT procedure codes missing'],
          discrepancies: [],
          confidence: 0.94,
          requires_human_review: true,
          review_reasons: ['Missing CPT codes'],
          source_references: [{ filename: 'priya_pt_invoice.png', page: 1, excerpt: 'Unpaid INR 30,000' }],
          is_synthetic_fixture: true,
          extraction_method: 'rapidocr_paddle_onnx',
        },
        extraction_method: 'rapidocr_paddle_onnx',
        confidence: 0.94,
        requires_human_review: true,
      },
    },
  ],
  patients: [
    {
      patient_key: 'PAT-AARAV',
      full_name: 'Aarav Sen',
      primary_policy_id: 'PLAN-B-INS2',
      secondary_policy_id: 'PLAN-A-INS1',
      cob_rationale: 'Aarav is primary policyholder under Plan B.',
    },
  ],
  settlements: [
    {
      patient_key: 'PAT-AARAV',
      patient_name: 'Aarav Sen',
      medical_event: 'Upcoming ACL Reconstruction Surgery',
      primary_policy_id: 'PLAN-B-INS2',
      secondary_policy_id: 'PLAN-A-INS1',
      billed_amount: '450000.00',
      eligible_expense: '450000.00',
      contractual_writeoff: '0.00',
      excluded_amount: '0.00',
      primary_eob: {
        eob_id: 'EOB-P1',
        policy_id: 'PLAN-B-INS2',
        insurer_id: 'INSURER_2',
        billed_amount: '450000.00',
        allowed_amount: '450000.00',
        excluded_amount: '0.00',
        contractual_writeoff: '0.00',
        deductible_applied: '20000.00',
        copayment_applied: '0.00',
        coinsurance_applied: '86000.00',
        primary_payment: '300000.00',
        patient_responsibility: '150000.00',
        remaining_annual_benefit: '0.00',
        adjustment_reasons: ['Annual cap reached'],
      },
      secondary_eob: {
        eob_id: 'EOB-S1',
        policy_id: 'PLAN-A-INS1',
        insurer_id: 'INSURER_1',
        billed_amount: '450000.00',
        allowed_amount: '450000.00',
        excluded_amount: '0.00',
        contractual_writeoff: '0.00',
        deductible_credit_applied: '10000.00',
        deductible_applied: '15000.00',
        copayment_applied: '0.00',
        coinsurance_applied: '27000.00',
        secondary_payment: '108000.00',
        patient_responsibility: '42000.00',
        remaining_annual_benefit: '392000.00',
        adjustment_reasons: ['Partial credit applied'],
      },
      baseline_patient_liability: '150000.00',
      dual_patient_liability: '42000.00',
      patient_savings: '108000.00',
      savings_explanation: 'Coordinated savings of ₹1,08,000.00.',
      accounting_equation_valid: true,
      accounting_equation_check: {},
      alternative_scenarios: [
        {
          scenario_label: 'Configured Plan Rules',
          rollover_rule: 'partial_credit',
          cob_method: 'remaining_cost_sharing',
          primary_payment: '300000.00',
          secondary_payment: '108000.00',
          patient_responsibility: '42000.00',
          savings_vs_baseline: '108000.00',
          permissible: true,
          note: 'Permissible',
        },
      ],
      explain_my_bill: [
        {
          item_key: 'billed_amount',
          label: 'Total Billed Charges',
          amount: '450000.00',
          formula: '29888 + 29881',
          plain_language_explanation: 'Sum of surgical procedures.',
        },
      ],
    },
    {
      patient_key: 'PAT-PRIYA',
      patient_name: 'Priya Sen',
      medical_event: 'Completed Physical Therapy',
      primary_policy_id: 'PLAN-A-INS1',
      secondary_policy_id: 'PLAN-B-INS2',
      billed_amount: '30000.00',
      eligible_expense: '30000.00',
      contractual_writeoff: '0.00',
      excluded_amount: '0.00',
      primary_eob: {
        eob_id: 'EOB-P2',
        policy_id: 'PLAN-A-INS1',
        insurer_id: 'INSURER_1',
        billed_amount: '30000.00',
        allowed_amount: '30000.00',
        excluded_amount: '0.00',
        contractual_writeoff: '0.00',
        deductible_applied: '10000.00',
        copayment_applied: '500.00',
        coinsurance_applied: '3900.00',
        primary_payment: '15600.00',
        patient_responsibility: '14400.00',
        remaining_annual_benefit: '484400.00',
        adjustment_reasons: ['Deductible applied'],
      },
      secondary_eob: {
        eob_id: 'EOB-S2',
        policy_id: 'PLAN-B-INS2',
        insurer_id: 'INSURER_2',
        billed_amount: '30000.00',
        allowed_amount: '30000.00',
        excluded_amount: '0.00',
        contractual_writeoff: '0.00',
        deductible_credit_applied: '0.00',
        deductible_applied: '25000.00',
        copayment_applied: '0.00',
        coinsurance_applied: '900.00',
        secondary_payment: '3600.00',
        patient_responsibility: '10800.00',
        remaining_annual_benefit: '296400.00',
        adjustment_reasons: ['Standard COB'],
      },
      baseline_patient_liability: '14400.00',
      dual_patient_liability: '10800.00',
      patient_savings: '3600.00',
      savings_explanation: 'Coordinated savings of ₹3,600.00.',
      accounting_equation_valid: true,
      accounting_equation_check: {},
      alternative_scenarios: [],
      explain_my_bill: [],
    },
  ],
  trace_events: [
    {
      agent_name: 'Intake Agent',
      node_name: 'intake',
      status: 'COMPLETED',
      tool_called: 'DocumentExtractionPipeline',
      input_summary: '4 files',
      output_summary: 'Identified 2 patients',
      decision: 'Proceed to Medical Document Agent',
      validation_status: 'VALID',
      retry_count: 0,
    },
  ],
  generated_documents: [
    {
      id: 'DOC-PA-1',
      doc_category: 'PREAUTH_PRIMARY',
      title: 'Aarav Primary Pre-Authorization Letter (Insurer 2 — Plan B)',
      mime_type: 'application/pdf',
      is_draft: true,
      download_url: '/api/cases/CASE-TEST01/documents/DOC-PA-1/download',
      preview_url: '/api/cases/CASE-TEST01/documents/DOC-PA-1/preview',
    },
  ],
  human_review_actions: [],
  cob_decisions: {},
  eligibility_results: {},
  preauth_records: [],
  audio_briefings: {
    household: {
      scope: 'household',
      transcript: 'Household audio briefing transcript.',
      audio_url: '/api/cases/CASE-TEST01/audio/household',
      audio_generated: true,
      provider: 'macos_say_wav',
      fallback_mode: 'browser_web_speech_available',
    },
  },
  evidence_trail: [
    {
      decision_id: 'COB-PAT-AARAV',
      category: 'COB_ORDER',
      statement: 'Insurer 2 selected as primary.',
      evidence_links: ['Policy:PLAN-B-INS2'],
    },
  ],
  conflicts_detected: [],
  missing_info_flags: [],
  pending_primary_eob: false,
  human_review_reasons: ['PT invoice lacks explicit CPT codes'],
  coverage_score: {
    overall_score: 86,
    label: 'Coverage & Documentation Completeness Index',
    disclaimer: 'Not a claim approval probability.',
    components: [{ key: 'doc', label: 'Document Availability', score: 100, weight: 0.2 }],
  },
  readiness_checklist: [
    {
      id: 'unverified_codes',
      severity: 'MEDIUM',
      title: 'Unverified Candidate Codes',
      status: 'REVIEW_NEEDED',
      detail: 'PT codes require verification.',
    },
  ],
};

describe('DuCO-Agent Frontend Suite', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    globalThis.fetch = vi.fn((url: RequestInfo | URL) => {
      const urlStr = String(url);
      if (urlStr.includes('/api/scenarios')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              active_scenario_id: 'default_mumbai_dual',
              scenarios: [
                { scenario_id: 'default_mumbai_dual', name: 'Baseline Case', description: 'Default' },
              ],
            }),
            { status: 200 }
          )
        );
      }
      if (urlStr.includes('/api/cases/load-synthetic-demo')) {
        return Promise.resolve(new Response(JSON.stringify(MOCK_CASE), { status: 200 }));
      }
      if (urlStr.includes('/what-if')) {
        const sim = {
          ...MOCK_CASE.settlements[0],
          dual_patient_liability: '0.00',
          secondary_eob: { ...MOCK_CASE.settlements[0].secondary_eob, secondary_payment: '150000.00' },
        };
        return Promise.resolve(new Response(JSON.stringify(sim), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: 'Simulated API Error' }), { status: 500 }));
    }) as any;
  });

  it('runs demo case, displays combined ₹4,80,000 dashboard metrics, trace, docs, and simulates What-If', async () => {
    render(<App />);

    expect(screen.getByText('DuCO-Agent')).toBeInTheDocument();

    const runBtn = screen.getByRole('button', { name: /Run Synthetic Demo Case/i });
    fireEvent.click(runBtn);

    await waitFor(() => {
      expect(screen.getByText(/4,80,000\.00/)).toBeInTheDocument();
      expect(screen.getByText('86')).toBeInTheDocument();
    });

    // Agent Activity tab
    fireEvent.click(screen.getByRole('button', { name: /Agent Activity/i }));
    expect(screen.getByText('Intake Agent')).toBeInTheDocument();
    expect(screen.getByText(/Human Review Checkpoint Active/i)).toBeInTheDocument();

    // Document Intake tab
    fireEvent.click(screen.getByRole('button', { name: /Document Intake/i }));
    expect(screen.getByText('priya_pt_invoice.png')).toBeInTheDocument();

    // Docs & Audio tab
    fireEvent.click(screen.getByRole('button', { name: /Docs & Audio/i }));
    expect(screen.getByText(/Aarav Primary Pre-Authorization Letter/i)).toBeInTheDocument();
    expect(screen.getByText(/Household audio briefing transcript/i)).toBeInTheDocument();

    // Claims & What-If Simulator tab
    fireEvent.click(screen.getByRole('button', { name: /Claims & What-If/i }));
    const simBtn = screen.getByRole('button', { name: /Simulate Outcome/i });
    fireEvent.click(simBtn);

    await waitFor(() => {
      expect(screen.getByText(/Simulated Secondary Paid/i)).toBeInTheDocument();
    });
  });

  it('displays error banner gracefully when backend returns an error', async () => {
    globalThis.fetch = vi.fn((url: RequestInfo | URL) => {
      if (String(url).includes('/api/scenarios')) {
        return Promise.resolve(new Response(JSON.stringify({ scenarios: [] }), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify({ detail: 'Backend offline' }), { status: 503 }));
    }) as any;

    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /Run Synthetic Demo Case/i }));

    await waitFor(() => {
      expect(screen.getByText('Backend offline')).toBeInTheDocument();
    });
  });
});
