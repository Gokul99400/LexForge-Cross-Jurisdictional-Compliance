import { ArrowLeftRight } from 'lucide-react';
import { Modal } from '@/components/common/Modal';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { Disclaimer } from '@/components/common/Disclaimer';
import type { Conflict } from '@/types';

const Block = ({ title, children }: { title: string; children: React.ReactNode }) => <section><h3 className="h-section mb-1">{title}</h3><div className="text-sm text-muted">{children}</div></section>;

export function ConflictDetailDrawer({ conflict, onClose }: { conflict: Conflict | null; onClose: () => void }) {
  return (
    <Modal open={!!conflict} onOpenChange={(o) => !o && onClose()} side="right" wide title={conflict?.issue ?? ''} description={conflict ? `${conflict.id} — example issue for investigation` : ''}>
      {conflict && (
        <div className="space-y-5">
          <div className="flex flex-wrap gap-2"><StatusBadge status={conflict.classification} /><StatusBadge status={conflict.reviewStatus} /></div>
          <Disclaimer tone="warn">Example issue for investigation. This is not a verified legal finding.</Disclaimer>
          <section aria-label="Obligation comparison" className="grid items-stretch gap-2 md:grid-cols-[1fr_auto_1fr]">
            <div className="rounded-md border border-blue-200 bg-blue-50/50 p-3"><div className="mb-1 flex items-center gap-2"><JurisdictionBadge name={conflict.jurisdictionA} /><span className="text-xs font-semibold">Obligation A</span></div><p className="text-sm">{conflict.obligationA}</p></div>
            <ArrowLeftRight className="mx-auto hidden h-5 w-5 self-center text-muted md:block" aria-hidden />
            <div className="rounded-md border border-teal/30 bg-teal/5 p-3"><div className="mb-1 flex items-center gap-2"><JurisdictionBadge name={conflict.jurisdictionB} /><span className="text-xs font-semibold">Obligation B</span></div><p className="text-sm">{conflict.obligationB}</p></div>
          </section>
          <Block title="Why the requirements may interact">{conflict.interaction}</Block>
          <Block title="Relevant legal provisions"><ul className="list-disc pl-5">{conflict.provisions.map((p) => <li key={p}>{p}</li>)}</ul></Block>
          <Block title="Exact legal evidence">{conflict.evidenceIds.length ? <p>Evidence IDs: {conflict.evidenceIds.join(', ')}. <span className="italic">[Exact quotation placeholders — populated by the backend.]</span></p> : 'No evidence records linked yet.'}</Block>
          <Block title="Conditions and exceptions">{conflict.conditions}</Block>
          <Block title="Missing facts"><ul className="list-disc pl-5">{conflict.missingFacts.map((m) => <li key={m}>{m}</li>)}</ul></Block>
          <Block title="Classification reasoning">{conflict.reasoning}</Block>
          <Block title="Proposed resolution">{conflict.resolution}</Block>
          <Block title="Engineering impact"><ul className="list-disc pl-5">{conflict.engineeringImpact.map((m) => <li key={m}>{m}</li>)}</ul></Block>
          <Block title="Human review status"><StatusBadge status={conflict.reviewStatus} /> <span className="ml-2">{conflict.humanReview}</span></Block>
        </div>
      )}
    </Modal>
  );
}
