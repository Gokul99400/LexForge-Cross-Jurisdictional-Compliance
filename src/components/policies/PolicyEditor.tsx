import { useEffect, useState } from 'react';
import { ArrowLeft, FileDown, Pencil, Save, Send } from 'lucide-react';
import { Button } from '@/components/common/Button';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { Disclaimer } from '@/components/common/Disclaimer';
import type { Policy } from '@/types';

interface Props { policy: Policy; onBack: () => void; onSave: (p: Policy) => Promise<void>; onSubmit: (p: Policy) => Promise<void> }
export function PolicyEditor({ policy, onBack, onSave, onSubmit }: Props) {
  const [draft, setDraft] = useState<Policy>(policy);
  const [editing, setEditing] = useState(false);
  const [dirty, setDirty] = useState(false);
  useEffect(() => { setDraft(policy); setDirty(false); setEditing(false); }, [policy]);
  const change = (k: string, v: string) => { setDraft({ ...draft, sections: { ...draft.sections, [k]: v } }); setDirty(true); };
  return (
    <div>
      <div className="no-print mb-4 flex flex-wrap items-center justify-between gap-2">
        <Button variant="ghost" onClick={onBack}><ArrowLeft className="h-4 w-4" /> All policies</Button>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setEditing(!editing)}><Pencil className="h-4 w-4" /> {editing ? 'Stop editing' : 'Edit Policy'}</Button>
          <Button variant="secondary" disabled={!dirty} onClick={async () => { await onSave(draft); setDirty(false); }}><Save className="h-4 w-4" /> Save Draft</Button>
          <Button variant="secondary" onClick={() => window.print()}><FileDown className="h-4 w-4" /> Export PDF</Button>
          <Button disabled={dirty} title={dirty ? 'Save your draft first' : undefined} onClick={() => onSubmit(draft)}><Send className="h-4 w-4" /> Submit for Review</Button>
        </div>
      </div>
      <article className="card print-area mx-auto max-w-3xl p-6 sm:p-8">
        <header className="mb-5 border-b border-line pb-4">
          <h2 className="text-xl font-semibold">{draft.name}</h2>
          <div className="mt-2 flex flex-wrap items-center gap-2"><StatusBadge status={draft.status} /><StatusBadge status={draft.reviewStatus} />{draft.jurisdictions.map((j) => <JurisdictionBadge key={j} name={j} />)}<span className="meta">Updated {draft.updated}</span></div>
          <Disclaimer tone="warn" className="mt-3">DRAFT — legal review is required before this policy is approved or relied upon. Mandatory legal rights must not be removed for business convenience.</Disclaimer>
        </header>
        <div className="space-y-5">
          {Object.entries(draft.sections).map(([k, v]) => (
            <section key={k}>
              <h3 className="h-section mb-1"><label htmlFor={`sec-${k}`}>{k}</label></h3>
              {editing ? <textarea id={`sec-${k}`} rows={3} className="input" value={v} onChange={(e) => change(k, e.target.value)} /> : <p id={`sec-${k}`} className="whitespace-pre-wrap text-sm text-muted">{v}</p>}
              {k === 'Evidence references' && <p className="mt-1 text-sm">{draft.evidenceIds.length ? draft.evidenceIds.join(', ') : 'No evidence linked.'}</p>}
            </section>
          ))}
        </div>
      </article>
    </div>
  );
}
