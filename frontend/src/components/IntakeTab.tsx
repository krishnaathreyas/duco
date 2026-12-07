import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Edit3,
  FileText,
  Play,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { CaseData, ExtractedDocument } from '../types';

interface Props {
  caseData: CaseData | null;
  loading: boolean;
  onUploadFiles: (files: File[], userQuery: string) => Promise<void>;
  onLoadSynthetic: () => Promise<void>;
  onRunAnalysis: (strictHumanReview: boolean) => Promise<void>;
  onManualOverride: (documentId: string, corrections: Record<string, any>) => Promise<void>;
}

export const IntakeTab: React.FC<Props> = ({
  caseData,
  loading,
  onUploadFiles,
  onLoadSynthetic,
  onRunAnalysis,
  onManualOverride,
}) => {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [userQuery, setUserQuery] = useState('');
  const [strictReview, setStrictReview] = useState(false);
  const [editingDoc, setEditingDoc] = useState<ExtractedDocument | null>(null);
  const [editPatient, setEditPatient] = useState('');
  const [editTotal, setEditTotal] = useState('');
  const [dragActive, setDragActive] = useState(false);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    const dropped = Array.from(e.dataTransfer.files);
    if (dropped.length > 0) setSelectedFiles((prev) => [...prev, ...dropped]);
  };

  const handleUploadSubmit = async () => {
    if (selectedFiles.length === 0) return;
    await onUploadFiles(selectedFiles, userQuery);
    setSelectedFiles([]);
  };

  const openEditModal = (doc: ExtractedDocument) => {
    setEditingDoc(doc);
    setEditPatient(doc.extracted?.structured.patient || '');
    const fin = doc.extracted?.structured.financial_summary || {};
    setEditTotal(fin.invoice_total || fin.stated_total || '');
  };

  const saveEdit = async () => {
    if (!editingDoc) return;
    const corrections: Record<string, any> = {};
    if (editPatient.trim()) {
      corrections.patient = editPatient.trim();
      if (editPatient.toLowerCase().includes('aarav')) corrections.patient_id = 'PAT-AARAV';
      if (editPatient.toLowerCase().includes('priya')) corrections.patient_id = 'PAT-PRIYA';
    }
    if (editTotal.trim() && editingDoc.extracted?.structured.financial_summary) {
      const finCopy = { ...editingDoc.extracted.structured.financial_summary };
      if ('invoice_total' in finCopy) finCopy.invoice_total = editTotal.trim();
      if ('stated_total' in finCopy) finCopy.stated_total = editTotal.trim();
      corrections.financial_summary = finCopy;
    }
    await onManualOverride(editingDoc.document_id, corrections);
    setEditingDoc(null);
  };

  return (
    <div className="space-y-6">
      {/* Upload Zone */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold text-[#0F2942]">Multi-Modal Document Intake</h2>
              <p className="text-xs text-slate-500">
                Supports PDF (MRI reports), PNG/JPG (invoices & surgical estimates via OCR), and TXT natural-language requests.
              </p>
            </div>
            <button
              onClick={onLoadSynthetic}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-teal-300 bg-teal-50 px-3 py-1.5 text-xs font-semibold text-teal-800 hover:bg-teal-100 cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Load 4 Synthetic Fixtures
            </button>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className={`mt-4 flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center cursor-pointer transition ${
              dragActive ? 'border-teal-500 bg-teal-50/50' : 'border-slate-300 bg-slate-50/50 hover:border-slate-400'
            }`}
          >
            <UploadCloud className="h-10 w-10 text-[#0F2942]" />
            <p className="mt-2 text-sm font-medium text-slate-800">
              Drag & drop medical documents here, or click to browse
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Accepted: .pdf, .png, .jpg, .jpeg, .txt (max 15 MB per file)
            </p>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.png,.jpg,.jpeg,.txt"
              className="hidden"
              onChange={(e) => {
                if (e.target.files) setSelectedFiles((prev) => [...prev, ...Array.from(e.target.files!)]);
              }}
            />
          </div>

          {selectedFiles.length > 0 && (
            <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-xs font-semibold text-slate-700">
                Queued for upload ({selectedFiles.length} file{selectedFiles.length > 1 ? 's' : ''}):
              </div>
              <ul className="mt-1.5 space-y-1 text-xs text-slate-600">
                {selectedFiles.map((f, i) => (
                  <li key={`${f.name}-${i}`} className="flex items-center justify-between">
                    <span>{f.name}</span>
                    <span className="font-mono-num">{(f.size / 1024).toFixed(1)} KB</span>
                  </li>
                ))}
              </ul>
              <button
                onClick={handleUploadSubmit}
                disabled={loading}
                className="mt-3 rounded-lg bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163A5F] cursor-pointer disabled:opacity-50"
              >
                {loading ? 'Uploading...' : 'Upload Queued Files'}
              </button>
            </div>
          )}

          <div className="mt-4">
            <label className="block text-xs font-medium text-slate-700">
              Natural-Language Household Request (Optional if uploading user_query.txt)
            </label>
            <textarea
              rows={3}
              value={userQuery}
              onChange={(e) => setUserQuery(e.target.value)}
              placeholder="Describe the patients, corporate plans, and medical events to coordinate..."
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-800 focus:border-teal-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Execution Control Panel */}
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs flex flex-col justify-between">
          <div>
            <h3 className="text-base font-semibold text-[#0F2942]">Analysis Controls</h3>
            <p className="mt-1 text-xs text-slate-500">
              Content-based classification runs even when filenames are misleading. Missing codes trigger verified coding lookup tools.
            </p>
            <div className="mt-4 rounded-lg bg-slate-50 p-3 text-xs space-y-2">
              <div className="flex justify-between">
                <span className="text-slate-500">Active Case</span>
                <span className="font-mono-num font-semibold text-slate-800">
                  {caseData?.case_id || 'None'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Documents Attached</span>
                <span className="font-mono-num font-semibold text-slate-800">
                  {caseData?.documents.length ?? 0}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Pipeline Status</span>
                <span className="font-semibold text-teal-700">{caseData?.status || 'IDLE'}</span>
              </div>
            </div>

            <label className="mt-4 flex items-start gap-2.5 text-xs text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={strictReview}
                onChange={(e) => setStrictReview(e.target.checked)}
                className="mt-0.5 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
              />
              <span>
                <strong>Pause at Human Review Gate</strong> before insurer adjudication whenever missing CPT/ICD-10 codes are flagged.
              </span>
            </label>
          </div>

          <button
            onClick={() => onRunAnalysis(strictReview)}
            disabled={loading || !caseData || caseData.documents.length === 0}
            className="mt-6 flex w-full items-center justify-center gap-2 rounded-lg bg-teal-600 px-4 py-2.5 text-sm font-semibold text-white shadow hover:bg-teal-500 disabled:opacity-50 cursor-pointer"
          >
            <Play className="h-4 w-4" />
            {loading ? 'Processing LangGraph...' : 'Start Multi-Agent Analysis'}
          </button>
        </div>
      </div>

      {/* Extracted Document Cards */}
      {caseData && caseData.documents.length > 0 && (
        <div className="space-y-4">
          <h3 className="text-base font-semibold text-[#0F2942]">
            Ingested Documents & Structured Extractions
          </h3>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {caseData.documents.map((doc) => {
              const st = doc.extracted?.structured;
              return (
                <div key={doc.document_id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-2.5">
                      <FileText className="mt-0.5 h-5 w-5 text-[#0F2942]" />
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-slate-900">{doc.original_filename}</span>
                          {doc.is_synthetic_fixture && (
                            <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700 border border-indigo-200">
                              SYNTHETIC FIXTURE
                            </span>
                          )}
                          {st?.manually_corrected && (
                            <span className="rounded bg-teal-50 px-1.5 py-0.5 text-[10px] font-semibold text-teal-700 border border-teal-200">
                              MANUALLY CORRECTED
                            </span>
                          )}
                        </div>
                        <div className="mt-0.5 text-xs text-slate-500">
                          Type: <strong>{doc.document_type || 'Pending'}</strong> · Patient:{' '}
                          <strong>{st?.patient || 'Pending'}</strong>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {doc.extracted && (
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-mono-num font-semibold ${
                            doc.extracted.confidence >= 0.85
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-amber-50 text-amber-700'
                          }`}
                        >
                          {Math.round(doc.extracted.confidence * 100)}% conf
                        </span>
                      )}
                      {doc.extracted && (
                        <button
                          onClick={() => openEditModal(doc)}
                          className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                        >
                          <Edit3 className="h-3 w-3" />
                          Correct
                        </button>
                      )}
                    </div>
                  </div>

                  {st && (
                    <div className="mt-3 space-y-2.5 text-xs">
                      <div className="text-slate-600">
                        Event: <span className="font-medium text-slate-900">{st.medical_event}</span> · Method:{' '}
                        <span className="font-mono-num">{st.extraction_method}</span>
                      </div>

                      {st.findings.length > 0 && (
                        <div>
                          <div className="font-semibold text-slate-700">Extracted Findings:</div>
                          <ul className="mt-1 list-disc pl-4 text-slate-600">
                            {st.findings.map((f, i) => (
                              <li key={i}>{f}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {st.procedures.length > 0 && (
                        <div>
                          <div className="font-semibold text-slate-700">Extracted Procedures:</div>
                          <div className="mt-1 space-y-1">
                            {st.procedures.map((p) => (
                              <div key={p.cpt_code} className="flex justify-between rounded bg-slate-50 px-2 py-1">
                                <span>
                                  <strong className="font-mono-num">CPT {p.cpt_code}</strong> — {p.description}
                                </span>
                                <span className="font-mono-num font-semibold">₹{p.estimated_cost}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {(st.inferred_candidate_codes.icd10.length > 0 ||
                        st.inferred_candidate_codes.cpt.length > 0) && (
                        <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-2.5">
                          <div className="font-semibold text-amber-900">
                            Inferred Candidate Codes (Pending Clinical Verification):
                          </div>
                          <div className="mt-1 flex flex-wrap gap-1.5">
                            {st.inferred_candidate_codes.icd10.map((c) => (
                              <span
                                key={c.code}
                                className="rounded bg-white px-2 py-0.5 font-mono-num text-[11px] font-medium text-amber-900 border border-amber-300"
                              >
                                ICD-10 {c.code}
                              </span>
                            ))}
                            {st.inferred_candidate_codes.cpt.map((c) => (
                              <span
                                key={c.code}
                                className="rounded bg-white px-2 py-0.5 font-mono-num text-[11px] font-medium text-amber-900 border border-amber-300"
                              >
                                CPT {c.code}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {st.missing_fields.length > 0 && (
                        <div className="flex items-start gap-1.5 text-amber-800">
                          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                          <span>Missing: {st.missing_fields.join('; ')}</span>
                        </div>
                      )}

                      {st.missing_fields.length === 0 && !st.requires_human_review && (
                        <div className="flex items-center gap-1.5 text-emerald-700">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          <span>All required fields extracted cleanly</span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Manual Correction Modal */}
      {editingDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <h3 className="text-base font-semibold text-[#0F2942]">
              Manual Field Correction — {editingDoc.original_filename}
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              Updating extracted fields records an audit event and automatically re-runs downstream LangGraph COB & financial calculations.
            </p>
            <div className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Patient Name</label>
                <input
                  type="text"
                  value={editPatient}
                  onChange={(e) => setEditPatient(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              {editTotal !== '' && (
                <div>
                  <label className="block text-xs font-medium text-slate-700">Total Amount (INR)</label>
                  <input
                    type="text"
                    value={editTotal}
                    onChange={(e) => setEditTotal(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-mono-num"
                  />
                </div>
              )}
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                onClick={() => setEditingDoc(null)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={saveEdit}
                disabled={loading}
                className="rounded-lg bg-teal-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-teal-500 cursor-pointer"
              >
                Save & Re-Run Pipeline
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
