import React from 'react';
import { FileSearch, ShieldCheck, Trash2 } from 'lucide-react';
import { CaseData } from '../types';

interface Props {
  caseData: CaseData | null;
  onDeleteCase: () => Promise<void>;
}

export const AuditTab: React.FC<Props> = ({ caseData, onDeleteCase }) => {
  if (!caseData) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        No active case to audit.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#0F2942]">Audit, Provenance & Transparency</h2>
          <p className="text-xs text-slate-500">
            Full evidence trail separating extracted facts from inferred candidate codes, policy rule provenance, and human review history.
          </p>
        </div>
        <button
          onClick={onDeleteCase}
          className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
        >
          <Trash2 className="h-3.5 w-3.5" />
          Delete Case & Purge Files
        </button>
      </div>

      {/* Evidence-Backed Reasoning */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-teal-600" />
          <h3 className="text-sm font-semibold text-[#0F2942]">Evidence-Backed Decisions</h3>
        </div>
        <div className="mt-3 space-y-2.5">
          {caseData.evidence_trail.map((ev) => (
            <div key={ev.decision_id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#0F2942]">{ev.category}</span>
                <span className="font-mono-num text-[11px] text-slate-500">{ev.decision_id}</span>
              </div>
              <p className="mt-1 text-slate-700">{ev.statement}</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {ev.evidence_links.map((lnk) => (
                  <span key={lnk} className="rounded bg-white px-2 py-0.5 font-mono-num text-[11px] text-teal-800 border border-teal-200">
                    {lnk}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Extracted Facts vs Inferred Candidates */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center gap-2">
          <FileSearch className="h-4 w-4 text-[#0F2942]" />
          <h3 className="text-sm font-semibold text-[#0F2942]">
            Extracted Document Facts vs. Model/Tool Inferences
          </h3>
        </div>
        <div className="mt-3 space-y-3 text-xs">
          {caseData.documents.map((d) => {
            const st = d.extracted?.structured;
            if (!st) return null;
            return (
              <div key={d.document_id} className="rounded-lg border border-slate-200 p-3">
                <div className="font-semibold text-slate-900">
                  {d.original_filename} ({st.document_type})
                </div>
                <div className="mt-1 grid grid-cols-1 gap-2 md:grid-cols-2">
                  <div className="rounded bg-emerald-50/60 p-2">
                    <div className="font-semibold text-emerald-900">Directly Extracted Facts</div>
                    <div>Findings: {st.findings.join('; ') || 'None'}</div>
                    <div>Extracted Codes: {st.extracted_codes.join(', ') || 'None'}</div>
                  </div>
                  <div className="rounded bg-amber-50/60 p-2">
                    <div className="font-semibold text-amber-900">Inferred Candidate Codes (Require Verification)</div>
                    <div>
                      ICD-10:{' '}
                      {st.inferred_candidate_codes.icd10.map((c) => c.code).join(', ') || 'None'}
                    </div>
                    <div>
                      CPT: {st.inferred_candidate_codes.cpt.map((c) => c.code).join(', ') || 'None'}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Human Review Actions */}
      {caseData.human_review_actions.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-semibold text-[#0F2942]">Human Review & Override Log</h3>
          <div className="mt-2 space-y-2 text-xs">
            {caseData.human_review_actions.map((act) => (
              <div key={act.id} className="flex justify-between rounded bg-slate-50 p-2.5">
                <span>
                  <strong>{act.action}</strong> ({act.checkpoint_type}): {act.reviewer_note}
                </span>
                <span className="font-mono-num text-slate-500">{act.timestamp}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
