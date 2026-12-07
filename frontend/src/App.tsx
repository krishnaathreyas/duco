import React, { useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  Calculator,
  FileCheck2,
  FolderOpen,
  LayoutDashboard,
  Menu,
  ShieldAlert,
  UploadCloud,
  Users,
  X,
} from 'lucide-react';
import { api } from './api';
import { CaseData, ScenarioPreset } from './types';
import { OverviewTab } from './components/OverviewTab';
import { IntakeTab } from './components/IntakeTab';
import { AgentActivityTab } from './components/AgentActivityTab';
import { PatientCoverageTab } from './components/PatientCoverageTab';
import { FinancialSimulatorTab } from './components/FinancialSimulatorTab';
import { CostFlowTab } from './components/CostFlowTab';
import { DocumentsAudioTab } from './components/DocumentsAudioTab';
import { AuditTab } from './components/AuditTab';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'intake', label: 'Document Intake', icon: UploadCloud },
  { id: 'agents', label: 'Agent Activity', icon: Activity },
  { id: 'coverage', label: 'Patient Coverage', icon: Users },
  { id: 'financial', label: 'Claims & What-If', icon: Calculator },
  { id: 'costflow', label: 'Cost-Flow Visuals', icon: BarChart3 },
  { id: 'documents', label: 'Docs & Audio', icon: FolderOpen },
  { id: 'audit', label: 'Audit & Evidence', icon: FileCheck2 },
];

export function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [caseData, setCaseData] = useState<CaseData | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioPreset[]>([]);
  const [selectedScenario, setSelectedScenario] = useState('default_mumbai_dual');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    api
      .listScenarios()
      .then((res) => {
        setScenarios(res.scenarios || []);
        if (res.active_scenario_id) setSelectedScenario(res.active_scenario_id);
      })
      .catch(() => {
        // Non-blocking on initial render if API is starting
      });
  }, []);

  const handleLoadDemoAndAnalyze = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.loadSyntheticDemo(selectedScenario, true);
      setCaseData(data);
    } catch (err: any) {
      setError(err.message || 'Failed to run synthetic demo case');
    } finally {
      setLoading(false);
    }
  };

  const handleLoadSyntheticOnly = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.loadSyntheticDemo(selectedScenario, false);
      setCaseData(data);
    } catch (err: any) {
      setError(err.message || 'Failed to load synthetic fixtures');
    } finally {
      setLoading(false);
    }
  };

  const handleUploadFiles = async (files: File[], userQuery: string) => {
    setLoading(true);
    setError(null);
    try {
      let targetCase = caseData;
      if (!targetCase) {
        targetCase = await api.createCase(
          'Dual Insurance Coordination Case',
          selectedScenario,
          userQuery
        );
      }
      const updated = await api.uploadFiles(targetCase.case_id, files, userQuery);
      setCaseData(updated);
    } catch (err: any) {
      setError(err.message || 'Upload failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRunAnalysis = async (strictHumanReview: boolean) => {
    if (!caseData) return;
    setLoading(true);
    setError(null);
    try {
      const updated = await api.analyzeCase(caseData.case_id, {
        scenario_id: selectedScenario,
        strict_human_review: strictHumanReview,
      });
      setCaseData(updated);
    } catch (err: any) {
      setError(err.message || 'Analysis failed');
    } finally {
      setLoading(false);
    }
  };

  const handleManualOverride = async (documentId: string, corrections: Record<string, any>) => {
    if (!caseData) return;
    setLoading(true);
    setError(null);
    try {
      const updated = await api.overrideDocument(caseData.case_id, documentId, corrections);
      setCaseData(updated);
    } catch (err: any) {
      setError(err.message || 'Manual correction failed');
    } finally {
      setLoading(false);
    }
  };

  const handleHumanReview = async (
    action: 'APPROVED' | 'CORRECTED' | 'REJECTED',
    note: string
  ) => {
    if (!caseData) return;
    setLoading(true);
    setError(null);
    try {
      const updated = await api.submitHumanReview(caseData.case_id, action, note);
      setCaseData(updated);
    } catch (err: any) {
      setError(err.message || 'Human review action failed');
    } finally {
      setLoading(false);
    }
  };

  const handleSimulateWhatIf = async (payload: any) => {
    if (!caseData) throw new Error('No active case');
    return api.simulateWhatIf(caseData.case_id, payload);
  };

  const handleDeleteCase = async () => {
    if (!caseData) return;
    setLoading(true);
    try {
      await api.deleteCase(caseData.case_id);
      setCaseData(null);
      setActiveTab('overview');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F6F2] text-slate-900">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden cursor-pointer"
              aria-label="Toggle navigation"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F2942] text-teal-400 font-bold text-sm shadow-xs">
              DC
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-[#0F2942]">DuCO-Agent</h1>
                <span className="hidden sm:inline-block rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-teal-800 border border-teal-200">
                  Mock Insurer Mode
                </span>
              </div>
              <p className="text-[11px] text-slate-500">
                Intelligent coordination. Clearer coverage.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {caseData && (
              <div className="hidden sm:flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs">
                <span className="text-slate-500">Case:</span>
                <span className="font-mono-num font-semibold text-[#0F2942]">{caseData.case_id}</span>
                {caseData.requires_human_review && (
                  <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                    <ShieldAlert className="h-3 w-3" />
                    Review Flag
                  </span>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Desktop Subnav */}
        <nav className="hidden lg:block border-t border-slate-100 bg-white">
          <div className="mx-auto flex max-w-7xl gap-1 px-6">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`inline-flex items-center gap-1.5 border-b-2 px-3.5 py-2.5 text-xs font-semibold cursor-pointer transition ${
                    active
                      ? 'border-teal-600 text-[#0F2942]'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Icon className={`h-3.5 w-3.5 ${active ? 'text-teal-600' : 'text-slate-400'}`} />
                  {item.label}
                </button>
              );
            })}
          </div>
        </nav>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="border-t border-slate-200 bg-white px-4 py-2 lg:hidden">
            <div className="grid grid-cols-2 gap-1.5">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      setActiveTab(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold ${
                      activeTab === item.id
                        ? 'bg-[#0F2942] text-white'
                        : 'text-slate-700 hover:bg-slate-100'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </header>

      {/* Main Content */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {error && (
          <div className="mb-4 flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
            <span>{error}</span>
            <button onClick={() => setError(null)} className="font-semibold underline cursor-pointer">
              Dismiss
            </button>
          </div>
        )}

        {activeTab === 'overview' && (
          <OverviewTab
            caseData={caseData}
            scenarios={scenarios}
            selectedScenario={selectedScenario}
            onSelectScenario={setSelectedScenario}
            onLoadDemoAndAnalyze={handleLoadDemoAndAnalyze}
            onNavigate={setActiveTab}
            loading={loading}
          />
        )}
        {activeTab === 'intake' && (
          <IntakeTab
            caseData={caseData}
            loading={loading}
            onUploadFiles={handleUploadFiles}
            onLoadSynthetic={handleLoadSyntheticOnly}
            onRunAnalysis={handleRunAnalysis}
            onManualOverride={handleManualOverride}
          />
        )}
        {activeTab === 'agents' && (
          <AgentActivityTab
            caseData={caseData}
            loading={loading}
            onHumanReview={handleHumanReview}
          />
        )}
        {activeTab === 'coverage' && <PatientCoverageTab caseData={caseData} />}
        {activeTab === 'financial' && (
          <FinancialSimulatorTab caseData={caseData} onSimulateWhatIf={handleSimulateWhatIf} />
        )}
        {activeTab === 'costflow' && <CostFlowTab caseData={caseData} />}
        {activeTab === 'documents' && <DocumentsAudioTab caseData={caseData} />}
        {activeTab === 'audit' && <AuditTab caseData={caseData} onDeleteCase={handleDeleteCase} />}
      </main>
    </div>
  );
}

export default App;
