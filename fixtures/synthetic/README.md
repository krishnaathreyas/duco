# Synthetic Test Fixtures Notice

The four files in this directory (`priya_pt_invoice.png`, `aarav_mri_report.pdf`,
`surgeon_estimate.jpg`, and `user_query.txt`) are **synthetic test fixtures**
generated for local verification and demonstration because the original assessment
input files were not present in the repository or local workspace.

- **Clearly marked as synthetic**: All fixtures carry `[SYNTHETIC TEST FIXTURE]` markers
  and are flagged with `is_synthetic_fixture: true` when loaded into DuCO-Agent.
- **No fabricated provider credentials**: Clinic and hospital headers use illustrative
  synthetic facility names with no fabricated physician signatures or license numbers.
- **Faithful scenario fidelity**:
  1. `aarav_mri_report.pdf`: Complete tear of the anterior cruciate ligament (ACL) and
     medial meniscus tear; intentionally omits explicit ICD-10 codes so the coding
     lookup branch is genuinely exercised.
  2. `surgeon_estimate.jpg`: CPT `29888` (`INR 3,50,000`) + CPT `29881` (`INR 1,00,000`),
     Total `INR 4,50,000`.
  3. `priya_pt_invoice.png`: Unpaid `INR 30,000` physical therapy clinic invoice for
     chronic back pain with simulated handwritten clinical notes and no explicit
     CPT or ICD-10 codes.
  4. `user_query.txt`: Natural-language household dual-insurance coordination request.
