import { CaseData, ScenarioPreset, Settlement } from './types';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  async listScenarios(): Promise<{ active_scenario_id: string; scenarios: ScenarioPreset[] }> {
    const res = await fetch('/api/scenarios');
    return handleResponse(res);
  },

  async createCase(title: string, scenarioId: string, userQuery: string): Promise<CaseData> {
    const res = await fetch('/api/cases', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, scenario_id: scenarioId, user_query: userQuery }),
    });
    return handleResponse(res);
  },

  async loadSyntheticDemo(scenarioId = 'default_mumbai_dual', autoAnalyze = false): Promise<CaseData> {
    const res = await fetch(
      `/api/cases/load-synthetic-demo?scenario_id=${encodeURIComponent(scenarioId)}&auto_analyze=${autoAnalyze}`,
      { method: 'POST' }
    );
    return handleResponse(res);
  },

  async uploadFiles(caseId: string, files: File[], userQuery = ''): Promise<CaseData> {
    const form = new FormData();
    files.forEach((f) => form.append('files', f));
    if (userQuery) form.append('user_query', userQuery);
    const res = await fetch(`/api/cases/${caseId}/upload`, {
      method: 'POST',
      body: form,
    });
    return handleResponse(res);
  },

  async analyzeCase(
    caseId: string,
    opts: { scenario_id?: string; strict_human_review?: boolean; user_query?: string } = {}
  ): Promise<CaseData> {
    const res = await fetch(`/api/cases/${caseId}/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(opts),
    });
    return handleResponse(res);
  },

  async getCase(caseId: string): Promise<CaseData> {
    const res = await fetch(`/api/cases/${caseId}`);
    return handleResponse(res);
  },

  async overrideDocument(
    caseId: string,
    documentId: string,
    corrections: Record<string, any>
  ): Promise<CaseData> {
    const res = await fetch(`/api/cases/${caseId}/documents/${documentId}/override`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ corrections, rerun_workflow: true }),
    });
    return handleResponse(res);
  },

  async submitHumanReview(
    caseId: string,
    action: 'APPROVED' | 'CORRECTED' | 'REJECTED',
    reviewerNote: string,
    corrections: Record<string, any> = {}
  ): Promise<CaseData> {
    const res = await fetch(`/api/cases/${caseId}/human-review`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, reviewer_note: reviewerNote, corrections }),
    });
    return handleResponse(res);
  },

  async simulateWhatIf(
    caseId: string,
    payload: {
      patient_key: string;
      primary_deductible_satisfied_ytd: string;
      secondary_deductible_rollover_rule: string;
      secondary_deductible_credit_ratio: string;
      secondary_cob_method: string;
      allowed_ratio: string;
      exclude_meniscectomy_primary: boolean;
    }
  ): Promise<Settlement> {
    const res = await fetch(`/api/cases/${caseId}/what-if`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async deleteCase(caseId: string): Promise<{ deleted: boolean }> {
    const res = await fetch(`/api/cases/${caseId}`, { method: 'DELETE' });
    return handleResponse(res);
  },
};

export function formatINR(value: string | number | undefined | null): string {
  if (value === undefined || value === null || value === '') return '₹0.00';
  const num = typeof value === 'number' ? value : parseFloat(value);
  if (Number.isNaN(num)) return '₹0.00';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}
