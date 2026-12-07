import React, { useState } from 'react';
import { Download, Eye, FileText, Volume2, X } from 'lucide-react';
import { CaseData, GeneratedDocItem } from '../types';
import { formatINR } from '../api';

interface Props {
  caseData: CaseData | null;
}

export const DocumentsAudioTab: React.FC<Props> = ({ caseData }) => {
  const [previewDoc, setPreviewDoc] = useState<GeneratedDocItem | null>(null);
  const [audioScope, setAudioScope] = useState<'household' | 'aarav' | 'priya'>('household');
  const [speaking, setSpeaking] = useState(false);

  if (!caseData) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Run analysis first to generate pre-authorization letters, PT claim-support PDF, financial reports, and audio briefings.
      </div>
    );
  }

  const docs = caseData.generated_documents || [];
  const briefings = caseData.audio_briefings || {};
  const activeBriefing = briefings[audioScope] || Object.values(briefings)[0];

  const speakWithBrowserFallback = (text: string) => {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.onstart = () => setSpeaking(true);
    utter.onend = () => setSpeaking(false);
    window.speechSynthesis.speak(utter);
  };

  return (
    <div className="space-y-6">
      {/* Audio Briefing Section */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Volume2 className="h-5 w-5 text-teal-600" />
            <div>
              <h2 className="text-lg font-semibold text-[#0F2942]">Patient-Friendly Audio Briefing</h2>
              <p className="text-xs text-slate-500">
                Explains who pays first, secondary COB impact, expected patient liability, pending documents, and next steps.
              </p>
            </div>
          </div>

          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-1">
            {(['household', 'aarav', 'priya'] as const).map((sc) => (
              <button
                key={sc}
                onClick={() => setAudioScope(sc)}
                className={`rounded-md px-3 py-1 text-xs font-semibold capitalize cursor-pointer ${
                  audioScope === sc ? 'bg-[#0F2942] text-white' : 'text-slate-600'
                }`}
              >
                {sc}
              </button>
            ))}
          </div>
        </div>

        {activeBriefing ? (
          <div className="mt-4 space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              {activeBriefing.audio_url ? (
                <audio controls src={activeBriefing.audio_url} className="w-full max-w-lg" />
              ) : (
                <span className="text-xs text-amber-700">
                  Server WAV unavailable; using Browser Web Speech API fallback.
                </span>
              )}
              <button
                onClick={() => speakWithBrowserFallback(activeBriefing.transcript)}
                className="rounded-lg border border-teal-300 bg-teal-50 px-3 py-1.5 text-xs font-semibold text-teal-800 hover:bg-teal-100 cursor-pointer"
              >
                {speaking ? 'Speaking...' : 'Play via Browser Speech'}
              </button>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs leading-relaxed text-slate-700">
              <div className="mb-1 font-semibold text-[#0F2942]">
                Transcript ({activeBriefing.provider}):
              </div>
              {activeBriefing.transcript}
            </div>
          </div>
        ) : (
          <p className="mt-3 text-xs text-slate-500">No audio briefing generated yet.</p>
        )}
      </div>

      {/* Document Centre */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h3 className="text-base font-semibold text-[#0F2942]">
          Document Centre — Pre-Authorizations, PT Claim Support & Reports
        </h3>
        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          {docs.map((doc) => (
            <div key={doc.id} className="flex flex-col justify-between rounded-xl border border-slate-200 p-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <FileText className="h-4 w-4 text-[#0F2942]" />
                    <span className="text-sm font-semibold text-slate-900">{doc.title}</span>
                  </div>
                  {doc.is_draft && (
                    <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                      DRAFT
                    </span>
                  )}
                </div>
                <div className="mt-1 text-xs text-slate-500">
                  Category: {doc.doc_category} · Format: {doc.mime_type}
                </div>
              </div>
              <div className="mt-4 flex gap-2">
                <button
                  onClick={() => setPreviewDoc(doc)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                >
                  <Eye className="h-3.5 w-3.5" />
                  Preview
                </button>
                <a
                  href={doc.download_url}
                  download
                  className="inline-flex items-center gap-1 rounded-lg bg-[#0F2942] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#163A5F]"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download
                </a>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Structured EOBs */}
      {caseData.settlements.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <h3 className="text-base font-semibold text-[#0F2942]">Generated Explanation of Benefits (EOBs)</h3>
          <div className="mt-3 grid grid-cols-1 gap-4 lg:grid-cols-2">
            {caseData.settlements.map((s) => (
              <div key={s.patient_key} className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs space-y-2">
                <div className="font-semibold text-[#0F2942]">{s.patient_name} — {s.medical_event}</div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded bg-white p-2.5 border border-slate-200">
                    <div className="font-semibold text-slate-800">Primary EOB ({s.primary_eob.eob_id})</div>
                    <div>Paid: <strong className="font-mono-num">{formatINR(s.primary_eob.primary_payment)}</strong></div>
                    <div>Deductible: {formatINR(s.primary_eob.deductible_applied)}</div>
                    <div>Patient Resp: {formatINR(s.primary_eob.patient_responsibility)}</div>
                  </div>
                  <div className="rounded bg-white p-2.5 border border-slate-200">
                    <div className="font-semibold text-teal-800">Secondary EOB ({s.secondary_eob.eob_id})</div>
                    <div>Paid: <strong className="font-mono-num">{formatINR(s.secondary_eob.secondary_payment)}</strong></div>
                    <div>Ded Credit: {formatINR(s.secondary_eob.deductible_credit_applied)}</div>
                    <div>Final Resp: {formatINR(s.secondary_eob.patient_responsibility)}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Preview Modal */}
      {previewDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="flex h-[85vh] w-full max-w-4xl flex-col rounded-xl bg-white shadow-2xl overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <span className="text-sm font-semibold text-[#0F2942]">{previewDoc.title}</span>
              <button
                onClick={() => setPreviewDoc(null)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100 cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <iframe
              title={previewDoc.title}
              src={previewDoc.preview_url}
              className="flex-1 w-full bg-slate-100"
            />
          </div>
        </div>
      )}
    </div>
  );
};
