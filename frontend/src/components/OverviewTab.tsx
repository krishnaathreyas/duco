import React from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  Play,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react';
import { CaseData, ScenarioPreset } from '../types';
import { formatINR } from '../api';

interface Props {
  caseData: CaseData | null;
  scenarios: ScenarioPreset[];
  selectedScenario: string;
  onSelectScenario: (id: string) => void;
  onLoadDemoAndAnalyze: () => void;
  onNavigate: (tab: string) => void;
  loading: boolean;
}

export const OverviewTab: React.FC<Props> = ({
  caseData,
  scenarios,
  selectedScenario,
  onSelectScenario,
  onLoadDemoAndAnalyze,
  onNavigate,
  loading,
}) => {
  const settlements = caseData?.settlements ?? [];
  const totalBilled = settlements.reduce((acc, s) => acc + parseFloat(s.billed_amount || '0'), 0);
  const totalLiability = settlements.reduce((acc, s) => acc + parseFloat(s.dual_patient_liability || '0'), 0);
  const totalSavings = settlements.reduce((acc, s) => acc + parseFloat(s.patient_savings || '0'), 0);
  const totalPrimary = settlements.reduce(
    (acc, s) => acc + parseFloat(s.primary_eob?.primary_payment || '0'),
    0
  );
  const totalSecondary = settlements.reduce(
    (acc, s) => acc + parseFloat(s.secondary_eob?.secondary_payment || '0'),
    0
  );

  const coverageScore = caseData?.coverage_score;

  return (
    <div className="space-y-6">
      {/* Executive Hero Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-[#0F2942] via-[#15395B] to-[#0E4A5C] p-6 text-white shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-teal-200">
              <ShieldCheck className="h-3.5 w-3.5" />
              LangGraph Stateful Multi-Agent COB Engine
            </div>
            <h2 className="mt-2 text-2xl font-bold tracking-tight">
              {caseData ? caseData.title : 'Dual Insurance Coordination Command Centre'}
            </h2>
            <p className="mt-1 text-sm text-slate-200 max-w-2xl">
              Autonomous document extraction, policy coordination reasoning, deterministic Decimal adjudication,
              and compliant pre-authorization drafting — with zero invented medical codes or financial figures.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Select insurance scenario"
              value={selectedScenario}
              onChange={(e) => onSelectScenario(e.target.value)}
              className="rounded-lg border border-white/20 bg-white/10 px-3 py-2 text-sm text-white backdrop-blur focus:outline-none focus:ring-2 focus:ring-teal-400"
            >
              {scenarios.map((sc) => (
                <option key={sc.scenario_id} value={sc.scenario_id} className="text-slate-900">
                  {sc.name}
                </option>
              ))}
            </select>
            <button
              onClick={onLoadDemoAndAnalyze}
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-lg bg-teal-500 px-4 py-2 text-sm font-semibold text-slate-950 shadow hover:bg-teal-400 disabled:opacity-50 cursor-pointer transition"
            >
              <Play className="h-4 w-4" />
              {loading ? 'Running Agents...' : 'Run Synthetic Demo Case'}
            </button>
            <button
              onClick={() => onNavigate('intake')}
              className="inline-flex items-center gap-2 rounded-lg border border-white/25 bg-white/10 px-4 py-2 text-sm font-medium text-white hover:bg-white/20 cursor-pointer transition"
            >
              Upload Documents
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* KPI Metrics Row */}
      {!caseData || settlements.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center shadow-xs">
          <Sparkles className="mx-auto h-10 w-10 text-teal-600" />
          <h3 className="mt-3 text-lg font-semibold text-slate-900">
            {caseData?.pending_primary_eob
              ? 'Secondary Adjudication Blocked — Pending Primary EOB'
              : 'Ready to Coordinate Dual Insurance Claims'}
          </h3>
          <p className="mx-auto mt-1 max-w-xl text-sm text-slate-600">
            {caseData?.pending_primary_eob
              ? 'Primary Insurer 2 did not return an Explanation of Benefits. Per COB safety rules, secondary adjudication has been halted in PENDING_PRIMARY_EOB state.'
              : 'Upload the 4 medical & query documents in Document Intake, or click "Run Synthetic Demo Case" above to observe the 7-agent LangGraph workflow live.'}
          </p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-500">
                <span>Combined Medical Expenses</span>
                <Activity className="h-4 w-4 text-[#0F2942]" />
              </div>
              <div className="mt-2 font-mono-num text-2xl font-bold text-[#0F2942]">
                {formatINR(totalBilled)}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {caseData.patients.length} patients · 2 corporate plans
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-500">
                <span>Coordinated Insurer Payout</span>
                <ShieldCheck className="h-4 w-4 text-teal-600" />
              </div>
              <div className="mt-2 font-mono-num text-2xl font-bold text-teal-700">
                {formatINR(totalPrimary + totalSecondary)}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Primary {formatINR(totalPrimary)} + Secondary {formatINR(totalSecondary)}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-500">
                <span>Estimated Patient Liability</span>
                <Users className="h-4 w-4 text-amber-600" />
              </div>
              <div className="mt-2 font-mono-num text-2xl font-bold text-slate-900">
                {formatINR(totalLiability)}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Combined out-of-pocket after COB
              </p>
            </div>

            <div className="rounded-xl border border-teal-200 bg-teal-50/60 p-5 shadow-xs">
              <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-teal-800">
                <span>Potential COB Savings</span>
                <FileCheck2 className="h-4 w-4 text-teal-700" />
              </div>
              <div className="mt-2 font-mono-num text-2xl font-bold text-teal-800">
                {formatINR(totalSavings)}
              </div>
              <p className="mt-1 text-xs text-teal-700">
                Status: {caseData.status.replace(/_/g, ' ')}
              </p>
            </div>
          </div>

          {/* Patient Claim Cards + Insurer Status */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {settlements.map((s) => (
              <div key={s.patient_key} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-[#0F2942]">
                      {s.patient_name}
                    </span>
                    <h3 className="mt-1.5 text-base font-semibold text-slate-900">{s.medical_event}</h3>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                      s.accounting_equation_valid
                        ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                        : 'bg-rose-50 text-rose-700 border border-rose-200'
                    }`}
                  >
                    {s.accounting_equation_valid ? 'Math Verified' : 'Audit Alert'}
                  </span>
                </div>

                <div className="mt-4 grid grid-cols-3 gap-3 rounded-lg bg-slate-50 p-3 text-xs">
                  <div>
                    <div className="text-slate-500">Primary ({s.primary_policy_id})</div>
                    <div className="mt-0.5 font-mono-num text-sm font-semibold text-[#0F2942]">
                      {formatINR(s.primary_eob.primary_payment)}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Secondary ({s.secondary_policy_id})</div>
                    <div className="mt-0.5 font-mono-num text-sm font-semibold text-teal-700">
                      {formatINR(s.secondary_eob.secondary_payment)}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Patient Responsibility</div>
                    <div className="mt-0.5 font-mono-num text-sm font-semibold text-slate-900">
                      {formatINR(s.dual_patient_liability)}
                    </div>
                  </div>
                </div>
                <p className="mt-3 text-xs leading-relaxed text-slate-600">{s.savings_explanation}</p>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Coverage Intelligence Score & Documentation Readiness Assessment */}
      {caseData && (coverageScore || caseData.readiness_checklist.length > 0) && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {coverageScore && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-base font-semibold text-[#0F2942]">{coverageScore.label}</h3>
                  <p className="text-xs text-slate-500">{coverageScore.disclaimer}</p>
                </div>
                <div className="flex h-14 w-14 items-center justify-center rounded-full border-4 border-teal-500 bg-teal-50 font-mono-num text-lg font-bold text-[#0F2942]">
                  {coverageScore.overall_score}
                </div>
              </div>
              <div className="mt-4 space-y-2.5">
                {coverageScore.components.map((comp) => (
                  <div key={comp.key}>
                    <div className="flex justify-between text-xs">
                      <span className="font-medium text-slate-700">{comp.label}</span>
                      <span className="font-mono-num text-slate-600">
                        {comp.score}% (wt {Math.round(comp.weight * 100)}%)
                      </span>
                    </div>
                    <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-[#0F2942] to-teal-500 transition-all"
                        style={{ width: `${comp.score}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h3 className="text-base font-semibold text-[#0F2942]">
              Documentation Readiness Assessment
            </h3>
            <p className="text-xs text-slate-500">
              Explainable gap checklist (identifies missing evidence & unverified codes; not a claim approval guarantee).
            </p>
            <div className="mt-4 space-y-2.5">
              {caseData.readiness_checklist.map((item) => (
                <div
                  key={item.id}
                  className={`flex items-start gap-3 rounded-lg border p-3 ${
                    item.severity === 'HIGH'
                      ? 'border-rose-200 bg-rose-50/70'
                      : item.severity === 'MEDIUM'
                      ? 'border-amber-200 bg-amber-50/60'
                      : 'border-emerald-200 bg-emerald-50/60'
                  }`}
                >
                  {item.severity === 'OK' ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  ) : (
                    <AlertTriangle
                      className={`mt-0.5 h-4 w-4 shrink-0 ${
                        item.severity === 'HIGH' ? 'text-rose-600' : 'text-amber-600'
                      }`}
                    />
                  )}
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-slate-900">{item.title}</span>
                      <span className="rounded bg-white/80 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                        {item.status}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-600">{item.detail}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
