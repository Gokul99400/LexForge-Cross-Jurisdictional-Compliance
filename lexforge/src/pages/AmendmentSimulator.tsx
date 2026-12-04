import { useState } from 'react';
import { Loader2, Play } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { Button } from '@/components/common/Button';
import { Field } from '@/components/common/FormControls';
import { Tabs } from '@/components/common/Tabs';
import { Disclaimer } from '@/components/common/Disclaimer';
import { BeforeAfter } from '@/components/amendments/BeforeAfter';
import { demoAmendment } from '@/data/amendments';
import { documents, provisions } from '@/data/documents';
import { amendmentService } from '@/services/amendmentService';
import { useToast } from '@/hooks/useToast';
import type { Amendment, ImpactReport } from '@/types';

const List = ({ title, items }: { title: string; items: string[] }) => <section className="card p-4"><h3 className="h-section mb-2">{title}</h3><ul className="list-disc space-y-1 pl-5 text-sm text-muted">{items.map((i) => <li key={i}>{i}</li>)}</ul></section>;

export default function AmendmentSimulator() {
  const [a, setA] = useState<Amendment>(demoAmendment);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [report, setReport] = useState<ImpactReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState('Impact report');
  const toast = useToast();
  const provs = provisions.filter((p) => p.docId === a.documentId);
  const set = <K extends keyof Amendment>(k: K, v: Amendment[K]) => setA({ ...a, [k]: v });

  const run = async () => {
    const e: Record<string, string> = {};
    if (!a.title.trim()) e.title = 'Enter an amendment title.';
    if (!a.existingRule.trim()) e.existingRule = 'Enter the existing simulated rule.';
    if (!a.proposedChange.trim()) e.proposedChange = 'Enter the proposed simulated change.';
    if (!a.effectiveDate) e.effectiveDate = 'Choose a scenario date.';
    setErrors(e); if (Object.keys(e).length) return;
    setBusy(true); setReport(await amendmentService.simulate(a)); setBusy(false); toast('Simulation complete — impact report generated from demo data');
  };
  return (
    <>
      <PageHeader title="Regulatory Amendment Simulator" description="Explore how a simulated regulatory change affects existing architecture and policies." />
      <Disclaimer tone="warn" className="mb-4"><strong>SIMULATED AMENDMENT — NOT REAL LAW.</strong> Values below are fictional test data and say nothing about actual legal requirements.</Disclaimer>
      <form className="card mb-6 grid gap-4 p-5 sm:grid-cols-2" noValidate onSubmit={(e) => { e.preventDefault(); void run(); }}>
        <Field label="Legal document">{(id) => <select id={id} className="input" value={a.documentId} onChange={(e) => setA({ ...a, documentId: e.target.value, provision: provisions.find((p) => p.docId === e.target.value)?.id ?? '' })}>{documents.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>}</Field>
        <Field label="Provision">{(id) => <select id={id} className="input" value={a.provision} onChange={(e) => set('provision', e.target.value)}>{provs.length ? provs.map((p) => <option key={p.id} value={p.id}>{p.reference}</option>) : <option value="">No provisions in demo data</option>}</select>}</Field>
        <Field label="Amendment title" required error={errors.title}>{(id) => <input id={id} className="input" value={a.title} onChange={(e) => set('title', e.target.value)} />}</Field>
        <Field label="Effective date for scenario" required error={errors.effectiveDate}>{(id) => <input id={id} type="date" className="input" value={a.effectiveDate} onChange={(e) => set('effectiveDate', e.target.value)} />}</Field>
        <Field label="Existing simulated rule" required error={errors.existingRule}>{(id) => <textarea id={id} rows={2} className="input" value={a.existingRule} onChange={(e) => set('existingRule', e.target.value)} />}</Field>
        <Field label="Proposed simulated change" required error={errors.proposedChange}>{(id) => <textarea id={id} rows={2} className="input" value={a.proposedChange} onChange={(e) => set('proposedChange', e.target.value)} />}</Field>
        <div className="flex justify-end gap-2 sm:col-span-2"><Button variant="secondary" onClick={() => { setA(demoAmendment); setErrors({}); setReport(null); }}>Reset to demo scenario</Button><Button type="submit" disabled={busy}>{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />} Simulate impact</Button></div>
      </form>
      {report && (
        <section aria-label="Simulation result">
          <p className="mb-2 text-xs font-semibold text-danger">SIMULATED AMENDMENT — NOT REAL LAW</p>
          <Tabs tabs={['Impact report', 'Before vs After']} active={tab} onChange={setTab} />
          {tab === 'Impact report' ? (
            <div className="grid gap-4 md:grid-cols-2">
              <List title="Affected obligations" items={report.affectedObligations} /><List title="Affected policies" items={report.affectedPolicies} />
              <List title="Affected architecture components" items={report.affectedComponents} /><List title="Changed implementation requirements" items={report.requirementChanges} />
              <List title="Tests requiring re-execution" items={report.testsToRerun} /><List title="Human review requirements" items={report.humanReview} />
            </div>
          ) : <BeforeAfter items={report.comparison} />}
        </section>
      )}
    </>
  );
}
