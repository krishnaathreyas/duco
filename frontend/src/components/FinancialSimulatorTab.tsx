import React, { useState } from 'react';
import { Calculator, CheckCircle2, HelpCircle, SlidersHorizontal } from 'lucide-react';
import { CaseData, Settlement } from '../types';
import { formatINR } from '../api';

interface Props {
  caseData: CaseData | null;
  onSimulateWhatIf: (payload: {
    patient_key: string;
    primary_deductible_satisfied_ytd: string;
    secondary_deductible_rollover_rule: string;
    secondary_deductible_credit_ratio: string;
    secondary_cob_method: string;
    allowed_ratio: string;
    exclude_meniscectomy_primary: boolean;
  }) => Promise<Settlement>;
}

export const FinancialSimulatorTab: React.FC<Props> = ({ caseData, onSimulateWhatIf }) => {
  const [selectedPatient, setSelectedPatient] = useState<'PAT-AARAV' | 'PAT-PRIYA'>('PAT-AARAV');
  const [selectedExplainIdx, setSelectedExplainIdx] = useState<number>(0);

  // What-If Simulator state
  const [dedSatisfied, setDedSatisfied] = useState('5000.00');
  const [rolloverRule, setRolloverRule] = useState('partial_credit');
  const [creditRatio, setCreditRatio] = useState('0.50');
  const [cobMethod, setCobMethod] = useState('remaining_cost_sharing');
  const [allowedRatio, setAllowedRatio] = useState('1.00');
  const [excludeMeniscectomy, setExcludeMeniscectomy] = useState(false);
  const [simResult, setSimResult] = useState<Settlement | null>(null);
  const [simLoading, setSimLoading] = useState(false);

  const settlements = caseData?.settlements ?? [];
  const activeSettlement = settlements.find((s) => s.patient_key === selectedPatient) || settlements[0];

  const runSimulation = async () => {
    if (!caseData) return;
    setSimLoading(true);
    try {
      const res = await onSimulateWhatIf({
        patient_key: selectedPatient,
        primary_deductible_satisfied_ytd: dedSatisfied,
        secondary_deductible_rollover_rule: rolloverRule,
        secondary_deductible_credit_ratio: creditRatio,
        secondary_cob_method: cobMethod,
        allowed_ratio: allowedRatio,
        exclude_meniscectomy_primary: excludeMeniscectomy,
      });
      setSimResult(res);
    } finally {
      setSimLoading(false);
    }
  };

  if (!caseData || settlements.length === 0 || !activeSettlement) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        No financial settlements available yet. Run analysis on uploaded documents first.
      </div>
    );
  }

  const explainItems = activeSettlement.explain_my_bill || [];
  const activeExplain = explainItems[selectedExplainIdx] || explainItems[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#0F2942]">
            Claim Adjudication, Explain My Bill & What-If Simulator
          </h2>
          <p className="text-xs text-slate-500">
            All figures computed deterministically with Python Decimal arithmetic. LLMs never perform financial math.
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          {settlements.map((s) => (
            <button
              key={s.patient_key}
              onClick={() => {
                setSelectedPatient(s.patient_key as 'PAT-AARAV' | 'PAT-PRIYA');
                setSelectedExplainIdx(0);
                setSimResult(null);
              }}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold cursor-pointer ${
                activeSettlement.patient_key === s.patient_key
                  ? 'bg-[#0F2942] text-white'
                  : 'text-slate-600'
              }`}
            >
              {s.patient_name}
            </button>
          ))}
        </div>
      </div>

      {/* Primary & Secondary Adjudication Breakdown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#0F2942]">
              Primary & Secondary EOB Breakdown
            </h3>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 border border-emerald-200">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Accounting Equation {activeSettlement.accounting_equation_valid ? 'PASS' : 'FAIL'}
            </span>
          </div>

          <div className="mt-4 divide-y divide-slate-100 text-xs">
            {[
              ['Billed / Eligible Expense', formatINR(activeSettlement.billed_amount)],
              ['Primary Allowed Amount', formatINR(activeSettlement.primary_eob.allowed_amount)],
              ['Contractual Write-Off (Non-Covered Adj.)', formatINR(activeSettlement.contractual_writeoff)],
              ['Excluded Charges', formatINR(activeSettlement.excluded_amount)],
              ['Primary Deductible Applied', formatINR(activeSettlement.primary_eob.deductible_applied)],
              ['Primary Copayment + Coinsurance', formatINR(parseFloat(activeSettlement.primary_eob.copayment_applied) + parseFloat(activeSettlement.primary_eob.coinsurance_applied))],
              [`Primary Insurer Payment (${activeSettlement.primary_policy_id})`, formatINR(activeSettlement.primary_eob.primary_payment)],
              ['Secondary Deductible Credit Applied', formatINR(activeSettlement.secondary_eob.deductible_credit_applied)],
              ['Secondary Deductible Applied', formatINR(activeSettlement.secondary_eob.deductible_applied)],
              [`Secondary COB Payment (${activeSettlement.secondary_policy_id})`, formatINR(activeSettlement.secondary_eob.secondary_payment)],
              ['Baseline Liability (Primary Only)', formatINR(activeSettlement.baseline_patient_liability)],
              ['Final Coordinated Patient Liability', formatINR(activeSettlement.dual_patient_liability)],
              ['Net COB Patient Savings', formatINR(activeSettlement.patient_savings)],
            ].map(([label, val]) => (
              <div key={label} className="flex items-center justify-between py-2">
                <span className="text-slate-600">{label}</span>
                <span className="font-mono-num font-semibold text-slate-900">{val}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Explain My Bill */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2">
              <HelpCircle className="h-4 w-4 text-teal-600" />
              <h3 className="text-sm font-semibold text-[#0F2942]">Explain My Bill (Interactive)</h3>
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              Select any line item below to inspect its exact mathematical formula and plain-language explanation.
            </p>
            <div className="mt-3 space-y-2">
              {explainItems.map((item, idx) => (
                <button
                  key={item.item_key}
                  onClick={() => setSelectedExplainIdx(idx)}
                  className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left text-xs cursor-pointer transition ${
                    selectedExplainIdx === idx
                      ? 'border-teal-500 bg-teal-50/70 font-semibold text-[#0F2942]'
                      : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                  }`}
                >
                  <span>{item.label}</span>
                  <span className="font-mono-num">{formatINR(item.amount)}</span>
                </button>
              ))}
            </div>
          </div>

          {activeExplain && (
            <div className="mt-4 rounded-lg bg-[#0F2942] p-4 text-white">
              <div className="text-xs font-semibold text-teal-300">{activeExplain.label}</div>
              <div className="mt-1 font-mono-num text-xs text-slate-200">
                Formula: {activeExplain.formula}
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-100">
                {activeExplain.plain_language_explanation}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Permissible Alternative COB Outcomes */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h3 className="text-sm font-semibold text-[#0F2942]">
          Permissible COB Settlement Alternatives (Contractual Order Preserved)
        </h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-4">Configuration</th>
                <th className="py-2 pr-4">Rollover / Method</th>
                <th className="py-2 pr-4 text-right">Primary Paid</th>
                <th className="py-2 pr-4 text-right">Secondary Paid</th>
                <th className="py-2 pr-4 text-right">Patient Liability</th>
                <th className="py-2 text-right">Savings vs Baseline</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {activeSettlement.alternative_scenarios.map((alt) => (
                <tr key={alt.scenario_label}>
                  <td className="py-2.5 pr-4 font-medium text-slate-900">{alt.scenario_label}</td>
                  <td className="py-2.5 pr-4 font-mono-num text-slate-600">
                    {alt.rollover_rule} / {alt.cob_method}
                  </td>
                  <td className="py-2.5 pr-4 text-right font-mono-num">{formatINR(alt.primary_payment)}</td>
                  <td className="py-2.5 pr-4 text-right font-mono-num text-teal-700">{formatINR(alt.secondary_payment)}</td>
                  <td className="py-2.5 pr-4 text-right font-mono-num font-semibold">{formatINR(alt.patient_responsibility)}</td>
                  <td className="py-2.5 text-right font-mono-num text-emerald-700">{formatINR(alt.savings_vs_baseline)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* What-If Financial Simulator */}
      <div className="rounded-xl border border-teal-200 bg-white p-6 shadow-xs">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-5 w-5 text-teal-600" />
            <div>
              <h3 className="text-base font-semibold text-[#0F2942]">What-If Policy & Deductible Simulator</h3>
              <p className="text-xs text-slate-500">
                Adjust deductible satisfaction, rollover rules, allowed amounts, or exclusions to recompute deterministic outcomes live.
              </p>
            </div>
          </div>
          <button
            onClick={runSimulation}
            disabled={simLoading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163A5F] cursor-pointer disabled:opacity-50"
          >
            <Calculator className="h-4 w-4" />
            {simLoading ? 'Calculating...' : 'Simulate Outcome'}
          </button>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 text-xs">
          <div>
            <label className="block font-medium text-slate-700">Primary Deductible Satisfied YTD (₹)</label>
            <select
              aria-label="Primary Deductible Satisfied YTD"
              value={dedSatisfied}
              onChange={(e) => setDedSatisfied(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
            >
              <option value="0.00">₹0.00 (Unsatisfied)</option>
              <option value="5000.00">₹5,000.00 (Default Partial)</option>
              <option value="15000.00">₹15,000.00 (60% Satisfied)</option>
              <option value="25000.00">₹25,000.00 (100% Satisfied)</option>
            </select>
          </div>

          <div>
            <label className="block font-medium text-slate-700">Secondary Deductible Rollover Rule</label>
            <select
              aria-label="Secondary Deductible Rollover Rule"
              value={rolloverRule}
              onChange={(e) => {
                setRolloverRule(e.target.value);
                if (e.target.value === 'no_credit') setCreditRatio('0.00');
                if (e.target.value === 'partial_credit') setCreditRatio('0.50');
                if (e.target.value === 'full_credit') setCreditRatio('1.00');
              }}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
            >
              <option value="no_credit">No Deductible Credit (0%)</option>
              <option value="partial_credit">Partial Deductible Credit (50%)</option>
              <option value="full_credit">Full Deductible Credit (100%)</option>
              <option value="plan_specific">Plan-Specific Coordination</option>
            </select>
          </div>

          <div>
            <label className="block font-medium text-slate-700">Secondary COB Method</label>
            <select
              aria-label="Secondary COB Method"
              value={cobMethod}
              onChange={(e) => setCobMethod(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
            >
              <option value="remaining_cost_sharing">Remaining Cost Sharing (80% of balance)</option>
              <option value="standard_cob">Standard COB (Non-Duplication up to Allowed)</option>
              <option value="carve_out">Strict Carve-Out</option>
            </select>
          </div>

          <div>
            <label className="block font-medium text-slate-700">Insurer Allowed Fee Ratio</label>
            <select
              aria-label="Insurer Allowed Fee Ratio"
              value={allowedRatio}
              onChange={(e) => setAllowedRatio(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
            >
              <option value="1.00">100% of Billed (Full Contracted)</option>
              <option value="0.80">80% of Billed (UCR Cap / 20% Write-Off)</option>
              <option value="0.70">70% of Billed (Lower Fee Schedule)</option>
            </select>
          </div>

          {selectedPatient === 'PAT-AARAV' && (
            <label className="flex items-center gap-2 pt-5 text-xs font-medium text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={excludeMeniscectomy}
                onChange={(e) => setExcludeMeniscectomy(e.target.checked)}
                className="rounded border-slate-300 text-teal-600"
              />
              Exclude CPT 29881 (Meniscectomy) under Primary Plan B
            </label>
          )}
        </div>

        {simResult && (
          <div className="mt-5 grid grid-cols-1 gap-4 rounded-xl bg-slate-50 p-4 sm:grid-cols-4 border border-slate-200">
            <div>
              <div className="text-[11px] uppercase text-slate-500">Simulated Primary Paid</div>
              <div className="font-mono-num text-base font-bold text-[#0F2942]">
                {formatINR(simResult.primary_eob.primary_payment)}
              </div>
            </div>
            <div>
              <div className="text-[11px] uppercase text-slate-500">Simulated Secondary Paid</div>
              <div className="font-mono-num text-base font-bold text-teal-700">
                {formatINR(simResult.secondary_eob.secondary_payment)}
              </div>
            </div>
            <div>
              <div className="text-[11px] uppercase text-slate-500">Simulated Patient Liability</div>
              <div className="font-mono-num text-base font-bold text-slate-900">
                {formatINR(simResult.dual_patient_liability)}
              </div>
            </div>
            <div>
              <div className="text-[11px] uppercase text-slate-500">Delta vs Active Case</div>
              <div className="font-mono-num text-base font-bold text-indigo-700">
                {formatINR(
                  parseFloat(simResult.dual_patient_liability) -
                    parseFloat(activeSettlement.dual_patient_liability)
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
