import React, { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CaseData } from '../types';
import { formatINR } from '../api';

interface Props {
  caseData: CaseData | null;
}

export const CostFlowTab: React.FC<Props> = ({ caseData }) => {
  const [selectedPatient, setSelectedPatient] = useState<'PAT-AARAV' | 'PAT-PRIYA'>('PAT-AARAV');
  const settlements = caseData?.settlements ?? [];
  const s = settlements.find((item) => item.patient_key === selectedPatient) || settlements[0];

  if (!caseData || !s) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Run analysis to visualize the Patient/Provider → Primary Insurer → Secondary Insurer → Final Patient Liability flow.
      </div>
    );
  }

  const billed = parseFloat(s.billed_amount) || 1;
  const primPaid = parseFloat(s.primary_eob.primary_payment || '0');
  const secPaid = parseFloat(s.secondary_eob.secondary_payment || '0');
  const patResp = parseFloat(s.dual_patient_liability || '0');
  const writeoff = parseFloat(s.contractual_writeoff || '0');

  const pct = (val: number) => `${((val / billed) * 100).toFixed(1)}%`;

  const chartData = [
    {
      name: 'Primary Only (Baseline)',
      'Primary Insurer': primPaid,
      'Secondary COB': 0,
      'Patient Liability': parseFloat(s.baseline_patient_liability),
      'Write-Off': writeoff,
    },
    {
      name: 'Dual Coverage (Coordinated)',
      'Primary Insurer': primPaid,
      'Secondary COB': secPaid,
      'Patient Liability': patResp,
      'Write-Off': writeoff,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#0F2942]">Visual Cost-Flow & COB Waterfall</h2>
          <p className="text-xs text-slate-500">
            Payment allocation from provider charges through Primary and Secondary insurers to final patient responsibility.
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          {settlements.map((item) => (
            <button
              key={item.patient_key}
              onClick={() => setSelectedPatient(item.patient_key as 'PAT-AARAV' | 'PAT-PRIYA')}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold cursor-pointer ${
                s.patient_key === item.patient_key ? 'bg-[#0F2942] text-white' : 'text-slate-600'
              }`}
            >
              {item.patient_name}
            </button>
          ))}
        </div>
      </div>

      {/* Sankey-Style Flow Diagram */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h3 className="text-sm font-semibold text-[#0F2942]">
          Sankey-Style Payment Flow — {s.patient_name} ({s.medical_event})
        </h3>
        <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-4 items-center">
          <div className="rounded-xl border-2 border-[#0F2942] bg-[#0F2942] p-4 text-white">
            <div className="text-[11px] uppercase tracking-wider text-teal-200">1. Provider Billed</div>
            <div className="mt-1 font-mono-num text-xl font-bold">{formatINR(billed)}</div>
            <div className="mt-1 text-xs text-slate-200">100.0% of Total Claim</div>
          </div>

          <div className="rounded-xl border-2 border-sky-600 bg-sky-50 p-4">
            <div className="text-[11px] uppercase tracking-wider text-sky-800">
              2. Primary ({s.primary_policy_id})
            </div>
            <div className="mt-1 font-mono-num text-xl font-bold text-sky-950">{formatINR(primPaid)}</div>
            <div className="mt-1 text-xs font-semibold text-sky-800">{pct(primPaid)} absorbed</div>
          </div>

          <div className="rounded-xl border-2 border-teal-600 bg-teal-50 p-4">
            <div className="text-[11px] uppercase tracking-wider text-teal-800">
              3. Secondary ({s.secondary_policy_id})
            </div>
            <div className="mt-1 font-mono-num text-xl font-bold text-teal-950">{formatINR(secPaid)}</div>
            <div className="mt-1 text-xs font-semibold text-teal-800">{pct(secPaid)} coordinated</div>
          </div>

          <div className="rounded-xl border-2 border-amber-500 bg-amber-50 p-4">
            <div className="text-[11px] uppercase tracking-wider text-amber-800">
              4. Final Patient Liability
            </div>
            <div className="mt-1 font-mono-num text-xl font-bold text-amber-950">{formatINR(patResp)}</div>
            <div className="mt-1 text-xs font-semibold text-amber-800">
              {pct(patResp)} out-of-pocket {writeoff > 0 ? `(+ ${formatINR(writeoff)} write-off)` : ''}
            </div>
          </div>
        </div>

        {/* Proportional Flow Bar */}
        <div className="mt-6">
          <div className="flex h-7 w-full overflow-hidden rounded-lg border border-slate-200">
            {primPaid > 0 && (
              <div
                style={{ width: `${(primPaid / billed) * 100}%` }}
                className="bg-[#0F2942] flex items-center justify-center text-[11px] font-semibold text-white"
                title={`Primary: ${formatINR(primPaid)}`}
              >
                {pct(primPaid)}
              </div>
            )}
            {secPaid > 0 && (
              <div
                style={{ width: `${(secPaid / billed) * 100}%` }}
                className="bg-teal-600 flex items-center justify-center text-[11px] font-semibold text-white"
                title={`Secondary: ${formatINR(secPaid)}`}
              >
                {pct(secPaid)}
              </div>
            )}
            {patResp > 0 && (
              <div
                style={{ width: `${(patResp / billed) * 100}%` }}
                className="bg-amber-500 flex items-center justify-center text-[11px] font-semibold text-slate-950"
                title={`Patient: ${formatINR(patResp)}`}
              >
                {pct(patResp)}
              </div>
            )}
            {writeoff > 0 && (
              <div
                style={{ width: `${(writeoff / billed) * 100}%` }}
                className="bg-slate-300 flex items-center justify-center text-[11px] font-semibold text-slate-800"
                title={`Contractual Write-off: ${formatINR(writeoff)}`}
              >
                {pct(writeoff)}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Baseline vs Dual Coverage Recharts Comparison */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h3 className="text-sm font-semibold text-[#0F2942]">
          Baseline vs. Dual-Coverage Settlement Comparison (INR)
        </h3>
        <div className="mt-4 h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 10, right: 20, left: 20, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="name" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip formatter={(val: number) => formatINR(val)} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="Primary Insurer" stackId="a" fill="#0F2942" />
              <Bar dataKey="Secondary COB" stackId="a" fill="#0D9488" />
              <Bar dataKey="Patient Liability" stackId="a" fill="#F59E0B" />
              <Bar dataKey="Write-Off" stackId="a" fill="#94A3B8" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};
