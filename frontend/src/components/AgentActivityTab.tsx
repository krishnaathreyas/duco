import React, { useState } from 'react';
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Clock,
  RefreshCw,
  ShieldAlert,
  Wrench,
} from 'lucide-react';
import { CaseData } from '../types';

interface Props {
  caseData: CaseData | null;
  loading: boolean;
  onHumanReview: (action: 'APPROVED' | 'CORRECTED' | 'REJECTED', note: string) => Promise<void>;
}

export const AgentActivityTab: React.FC<Props> = ({ caseData, loading, onHumanReview }) => {
  const [note, setNote] = useState('Reviewed flagged candidate codes and verified patient details.');
  const traces = caseData?.trace_events ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-[#0F2942]">Agent Activity & Execution Trace</h2>
          <p className="text-xs text-slate-500">
            Genuine persisted LangGraph node transitions, tool invocations, validation loops, retries, and human review checkpoints.
          </p>
        </div>
        {caseData && (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-[#0F2942]">
            <Bot className="h-3.5 w-3.5 text-teal-600" />
            {traces.length} Recorded Node Transitions · Status: {caseData.status}
          </span>
        )}
      </div>

      {/* Human Review Checkpoint Banner */}
      {caseData && (caseData.requires_human_review || caseData.status === 'AWAITING_HUMAN_REVIEW') && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-5 shadow-xs">
          <div className="flex items-start gap-3">
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-amber-950">
                Human Review Checkpoint Active ({caseData.status})
              </h3>
              <p className="mt-1 text-xs text-amber-900">
                {caseData.human_review_reasons.length > 0
                  ? caseData.human_review_reasons.join(' | ')
                  : 'Candidate ICD-10/CPT codes or missing invoice details require human confirmation.'}
              </p>
              <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
                <input
                  type="text"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  className="flex-1 rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs text-slate-800"
                  placeholder="Enter reviewer verification note..."
                />
                <div className="flex gap-2">
                  <button
                    onClick={() => onHumanReview('APPROVED', note)}
                    disabled={loading}
                    className="rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-500 cursor-pointer disabled:opacity-50"
                  >
                    Approve & Resume
                  </button>
                  <button
                    onClick={() => onHumanReview('REJECTED', note)}
                    disabled={loading}
                    className="rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50 cursor-pointer disabled:opacity-50"
                  >
                    Reject Case
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Trace Timeline */}
      {traces.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No agent executions recorded yet. Load or upload documents and start analysis to observe the live execution trace.
        </div>
      ) : (
        <div className="relative space-y-4 pl-6 before:absolute before:left-2.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-slate-200">
          {traces.map((ev, idx) => {
            const isError = ev.status.includes('FAIL') || ev.status.includes('BLOCKED') || ev.status === 'RETRYING';
            const isPaused = ev.status.includes('PAUSED') || ev.status.includes('AWAITING');
            return (
              <div key={`${ev.node_name}-${idx}`} className="relative rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <span
                  className={`absolute -left-[22px] top-4 flex h-4 w-4 items-center justify-center rounded-full border-2 border-white ${
                    isError ? 'bg-rose-500' : isPaused ? 'bg-amber-500' : 'bg-teal-600'
                  }`}
                />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-[#0F2942]">{ev.agent_name}</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono-num text-[11px] text-slate-600">
                      node: {ev.node_name}
                    </span>
                    {ev.retry_count > 0 && (
                      <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                        <RefreshCw className="h-3 w-3" />
                        Retry #{ev.retry_count}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        isError
                          ? 'bg-rose-50 text-rose-700'
                          : isPaused
                          ? 'bg-amber-50 text-amber-800'
                          : 'bg-emerald-50 text-emerald-700'
                      }`}
                    >
                      {isError ? (
                        <AlertTriangle className="h-3 w-3" />
                      ) : isPaused ? (
                        <Clock className="h-3 w-3" />
                      ) : (
                        <CheckCircle2 className="h-3 w-3" />
                      )}
                      {ev.status}
                    </span>
                  </div>
                </div>

                {ev.tool_called && (
                  <div className="mt-2 inline-flex items-center gap-1.5 rounded bg-slate-50 px-2 py-1 font-mono-num text-[11px] text-slate-700">
                    <Wrench className="h-3 w-3 text-teal-600" />
                    {ev.tool_called}
                  </div>
                )}

                <div className="mt-2.5 grid grid-cols-1 gap-2 text-xs md:grid-cols-2">
                  <div className="rounded bg-slate-50/70 p-2">
                    <span className="font-semibold text-slate-600">Input / Scope: </span>
                    <span className="text-slate-700">{ev.input_summary}</span>
                  </div>
                  <div className="rounded bg-slate-50/70 p-2">
                    <span className="font-semibold text-slate-600">Output: </span>
                    <span className="text-slate-700">{ev.output_summary}</span>
                  </div>
                </div>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div>
                    <span className="font-semibold text-[#0F2942]">Decision: </span>
                    <span className="text-slate-700">{ev.decision}</span>
                  </div>
                  <span className="font-mono-num text-[11px] text-slate-500">
                    Validation: {ev.validation_status}
                  </span>
                </div>

                {ev.error_message && (
                  <div className="mt-2 rounded border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs text-rose-800">
                    Error: {ev.error_message}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
