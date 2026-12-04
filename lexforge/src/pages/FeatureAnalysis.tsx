import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Play, RotateCcw, Save } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { Button } from '@/components/common/Button';
import { Field, MultiSelect } from '@/components/common/FormControls';
import { AnalysisProgress } from '@/components/common/AnalysisProgress';
import { Disclaimer, LEGAL_NOTE } from '@/components/common/Disclaimer';
import { analysisService } from '@/services/analysisService';
import { useToast } from '@/hooks/useToast';
import type { FeatureInput } from '@/types';

const DRAFT_KEY = 'lexforge-feature-draft';
const example: FeatureInput = {
  productName: 'MediBridge International Healthcare', featureName: 'International Doctor Access',
  description: 'Allow authorised doctors located in Germany to access patient medical records stored in India for international medical consultation and continuity of healthcare.',
  jurisdictions: ['India', 'European Union'], dataCategories: ['Patient identity', 'Medical history', 'Diagnosis', 'Prescriptions', 'Laboratory reports', 'Consultation records'],
  origin: 'India', destination: 'Germany', purpose: 'International medical consultation.', controller: 'MediBridge International Healthcare', processor: 'MediBridge cloud hosting provider',
  userRoles: ['Authorised doctor', 'Patient'], storageLocation: 'India', recipients: ['Authorised doctors in Germany'], retention: '', specialCategory: true,
};
const blank: FeatureInput = { productName: '', featureName: '', description: '', jurisdictions: [], dataCategories: [], origin: '', destination: '', purpose: '', controller: '', processor: '', userRoles: [], storageLocation: '', recipients: [], retention: '', specialCategory: false };
const countries = ['India', 'Germany', 'European Union (other)', 'United States', 'United Kingdom'];

function loadInitial(): FeatureInput {
  try {
    const assistantDraft = sessionStorage.getItem('lexforge-assistant-feature-draft');
    if (assistantDraft) {
      sessionStorage.removeItem('lexforge-assistant-feature-draft');
      localStorage.setItem(DRAFT_KEY, assistantDraft);
    }
  } catch { /* browser storage unavailable */ }
  try { const raw = localStorage.getItem(DRAFT_KEY); if (raw) return { ...blank, ...(JSON.parse(raw) as Partial<FeatureInput>) }; } catch { /* storage unavailable */ }
  return example;
}

export default function FeatureAnalysis() {
  const [f, setF] = useState<FeatureInput>(loadInitial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [step, setStep] = useState<number | null>(null);
  const navigate = useNavigate(); const toast = useToast();
  const up = <K extends keyof FeatureInput>(k: K, v: FeatureInput[K]) => setF((p) => ({ ...p, [k]: v }));
  const txt = (k: 'productName' | 'featureName' | 'purpose' | 'controller' | 'processor' | 'retention') => (e: React.ChangeEvent<HTMLInputElement>) => up(k, e.target.value);

  const validate = () => {
    const e: Record<string, string> = {};
    if (!f.productName.trim()) e.productName = 'Enter the product name.';
    if (!f.featureName.trim()) e.featureName = 'Enter the feature name.';
    if (f.description.trim().length < 20) e.description = 'Describe the feature in at least 20 characters.';
    if (f.jurisdictions.length < 2) e.jurisdictions = 'Select at least two jurisdictions to compare.';
    if (f.dataCategories.length === 0) e.dataCategories = 'Select at least one data category.';
    if (!f.origin) e.origin = 'Select the data origin.';
    if (!f.destination) e.destination = 'Select the data destination.';
    if (!f.purpose.trim()) e.purpose = 'Enter the processing purpose.';
    if (!f.controller.trim()) e.controller = 'Enter the data controller.';
    setErrors(e); return Object.keys(e).length === 0;
  };
  const run = async () => {
    if (!validate()) { toast('Fix the highlighted fields before running the analysis', 'error'); return; }
    setStep(0);
    const { id } = await analysisService.run(f, setStep);
    navigate(`/feature-analysis/result/${id}`);
  };
  const saveDraft = () => { try { localStorage.setItem(DRAFT_KEY, JSON.stringify(f)); toast('Draft saved in this browser'); } catch { toast('Could not save the draft — browser storage is unavailable', 'error'); } };
  const clear = () => { setF(blank); setErrors({}); try { localStorage.removeItem(DRAFT_KEY); } catch { /* ignore */ } toast('Form cleared', 'info'); };

  if (step !== null) return <AnalysisProgress step={step} />;
  return (
    <>
      <PageHeader title="Product Feature Analysis" description="Submit a product feature for cross-jurisdictional regulatory analysis." />
      <Disclaimer className="mb-4">{LEGAL_NOTE} Running the analysis here only simulates the process with mock data.</Disclaimer>
      <form className="card space-y-6 p-5" noValidate onSubmit={(e) => { e.preventDefault(); void run(); }}>
        <section className="grid gap-4 sm:grid-cols-2" aria-label="Feature">
          <Field label="Product name" required error={errors.productName}>{(id) => <input id={id} className="input" value={f.productName} onChange={txt('productName')} />}</Field>
          <Field label="Feature name" required error={errors.featureName}>{(id) => <input id={id} className="input" value={f.featureName} onChange={txt('featureName')} />}</Field>
          <div className="sm:col-span-2"><Field label="Feature description" required error={errors.description}>{(id) => <textarea id={id} rows={3} className="input" value={f.description} onChange={(e) => up('description', e.target.value)} />}</Field></div>
          <div className="sm:col-span-2"><MultiSelect label="Jurisdictions involved" required options={['India', 'European Union', 'Germany']} value={f.jurisdictions} onChange={(v) => up('jurisdictions', v)} error={errors.jurisdictions} /></div>
          <div className="sm:col-span-2"><MultiSelect label="Data categories" required options={['Patient identity', 'Medical history', 'Diagnosis', 'Prescriptions', 'Laboratory reports', 'Consultation records', 'Billing data']} value={f.dataCategories} onChange={(v) => up('dataCategories', v)} error={errors.dataCategories} /></div>
        </section>
        <section className="grid gap-4 border-t border-line pt-5 sm:grid-cols-2" aria-label="Data flow">
          <Field label="Data origin" required error={errors.origin}>{(id) => <select id={id} className="input" value={f.origin} onChange={(e) => up('origin', e.target.value)}><option value="">Select…</option>{countries.map((c) => <option key={c}>{c}</option>)}</select>}</Field>
          <Field label="Data destination" required error={errors.destination}>{(id) => <select id={id} className="input" value={f.destination} onChange={(e) => up('destination', e.target.value)}><option value="">Select…</option>{countries.map((c) => <option key={c}>{c}</option>)}</select>}</Field>
          <Field label="Processing purpose" required error={errors.purpose}>{(id) => <input id={id} className="input" value={f.purpose} onChange={txt('purpose')} />}</Field>
          <Field label="Storage location">{(id) => <select id={id} className="input" value={f.storageLocation} onChange={(e) => up('storageLocation', e.target.value)}><option value="">Select…</option>{countries.map((c) => <option key={c}>{c}</option>)}</select>}</Field>
          <Field label="Data controller" required error={errors.controller}>{(id) => <input id={id} className="input" value={f.controller} onChange={txt('controller')} />}</Field>
          <Field label="Data processor">{(id) => <input id={id} className="input" value={f.processor} onChange={txt('processor')} />}</Field>
          <MultiSelect label="User roles" options={['Authorised doctor', 'Patient', 'Administrator', 'Support agent']} value={f.userRoles} onChange={(v) => up('userRoles', v)} />
          <MultiSelect label="Data-sharing recipients" options={['Authorised doctors in Germany', 'Hospitals', 'Insurers', 'Cloud provider']} value={f.recipients} onChange={(v) => up('recipients', v)} />
          <Field label="Intended retention period" hint="For example: 10 years, or leave blank if unknown.">{(id) => <input id={id} className="input" value={f.retention} onChange={txt('retention')} />}</Field>
          <label className="flex items-center gap-2 self-end pb-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-brand" checked={f.specialCategory} onChange={(e) => up('specialCategory', e.target.checked)} /> Includes health or other special-category data</label>
        </section>
        <div className="flex flex-wrap justify-end gap-2 border-t border-line pt-4">
          <Button variant="ghost" onClick={clear}><RotateCcw className="h-4 w-4" /> Clear Form</Button>
          <Button variant="secondary" onClick={saveDraft}><Save className="h-4 w-4" /> Save as Draft</Button>
          <Button type="submit"><Play className="h-4 w-4" /> Run Regulatory Analysis</Button>
        </div>
      </form>
    </>
  );
}
