import React, { useState } from 'react';
import { Shield, UserCheck } from 'lucide-react';
import { CaseData } from '../types';
import { formatINR } from '../api';

interface Props {
  caseData: CaseData | null;
}

export const PatientCoverageTab: React.FC<Props> = ({ caseData }) => {
  const [activePatient, setActivePatient] = useState<'PAT-AARAV' | 'PAT-PRIYA'>('PAT-AARAV');

  if (!caseData || caseData.patients.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Run analysis first to inspect Aarav Sen and Priya Sen’s separate policy & COB coverage profiles.
      </div>
    );
  }

  const patient = caseData.patients.find((p) => p.patient_key === activePatient) || caseData.patients[0];
  const eligMap = caseData.eligibility_results?.[patient.patient_key] || {};
  const primElig = eligMap[patient.primary_policy_id];
  const secElig = eligMap[patient.secondary_policy_id];

  const renderPolicyCard = (label: string, badgeColor: string, elig: any) => {
    if (!elig) return null;
    const dedTotal = parseFloat(elig.annual_deductible || '0');
    const dedSatisfied = parseFloat(elig.deductible_satisfied_ytd || '0');
    const dedPct = dedTotal > 0 ? Math.min(100, Math.round((dedSatisfied / dedTotal) * 100)) : 0;

    return (
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-start justify-between">
          <div>
            <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${badgeColor}`}>
              {label}
            </span>
            <h3 className="mt-2 text-base font-semibold text-[#0F2942]">{elig.plan_name}</h3>
            <p className="text-xs text-slate-500">
              {elig.insurer_name} · Policy ID: <span className="font-mono-num">{elig.policy_id}</span>
            </p>
          </div>
          <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700 border border-emerald-200">
            {elig.eligible ? 'ELIGIBLE' : 'INELIGIBLE'}
          </span>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-3 text-xs">
          <div>
            <div className="text-slate-500">Member Role</div>
            <div className="font-semibold text-slate-900">{elig.member_role}</div>
          </div>
          <div>
            <div className="text-slate-500">Network Status</div>
            <div className="font-semibold text-teal-700">{elig.network_status}</div>
          </div>
          <div>
            <div className="text-slate-500">Member ID</div>
            <div className="font-mono-num font-semibold text-slate-900">{elig.member_id}</div>
          </div>
          <div>
            <div className="text-slate-500">Annual Maximum Benefit</div>
            <div className="font-mono-num font-semibold text-slate-900">{formatINR(elig.annual_maximum)}</div>
          </div>
        </div>

        {/* Deductible Progress */}
        <div className="mt-4">
          <div className="flex justify-between text-xs">
            <span className="font-medium text-slate-700">Annual Deductible Progress (YTD)</span>
            <span className="font-mono-num text-slate-600">
              {formatINR(dedSatisfied)} / {formatINR(dedTotal)} ({dedPct}%)
            </span>
          </div>
          <div className="mt-1.5 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-[#0F2942]" style={{ width: `${dedPct}%` }} />
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Remaining deductible: {formatINR(elig.remaining_deductible)}
          </div>
        </div>

        {/* Coordination & Exclusions */}
        <div className="mt-4 border-t border-slate-100 pt-3 text-xs space-y-1.5">
          <div>
            <span className="font-semibold text-slate-700">COB Method: </span>
            <span className="font-mono-num text-slate-600">
              {elig.coordination_rules?.secondary_cob_method} | Rollover:{' '}
              {elig.coordination_rules?.deductible_rollover_rule}
            </span>
          </div>
          <div>
            <span className="font-semibold text-slate-700">Exclusions: </span>
            <span className="text-slate-600">{(elig.exclusions || []).join(', ')}</span>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#0F2942]">Patient & Coverage Profiles</h2>
          <p className="text-xs text-slate-500">
            Cross-enrolled corporate health plans with verified primary/secondary coordination order (Illustrative Mock Policies).
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          {(['PAT-AARAV', 'PAT-PRIYA'] as const).map((pkey) => (
            <button
              key={pkey}
              onClick={() => setActivePatient(pkey)}
              className={`rounded-md px-4 py-1.5 text-xs font-semibold cursor-pointer transition ${
                activePatient === pkey
                  ? 'bg-[#0F2942] text-white'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {pkey === 'PAT-AARAV' ? 'Aarav Sen (ACL Surgery)' : 'Priya Sen (Physical Therapy)'}
            </button>
          ))}
        </div>
      </div>

      {/* COB Rationale Card */}
      <div className="rounded-xl border border-teal-200 bg-teal-50/70 p-4 flex items-start gap-3">
        <UserCheck className="mt-0.5 h-5 w-5 shrink-0 text-teal-700" />
        <div className="text-xs text-teal-950">
          <div className="font-semibold">COB Determination for {patient.full_name}</div>
          <p className="mt-0.5">{patient.cob_rationale}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {renderPolicyCard('PRIMARY COVERAGE (PAYS FIRST)', 'bg-[#0F2942] text-white', primElig)}
        {renderPolicyCard('SECONDARY COVERAGE (COB)', 'bg-teal-100 text-teal-900', secElig)}
      </div>

      <div className="flex items-center gap-2 text-xs text-slate-500">
        <Shield className="h-3.5 w-3.5" />
        <span>All policy limits, deductibles, and coinsurance shares are illustrative mock contracts served by Insurer 1 & Insurer 2 APIs.</span>
      </div>
    </div>
  );
};
