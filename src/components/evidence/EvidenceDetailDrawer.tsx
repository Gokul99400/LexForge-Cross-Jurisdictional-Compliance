import { Modal } from '@/components/common/Modal';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { Disclaimer } from '@/components/common/Disclaimer';
import type { Evidence } from '@/types';

const KV = ({ k, v }: { k: string; v: string }) => <div><dt className="meta">{k}</dt><dd className="break-words text-sm">{v}</dd></div>;

export function EvidenceDetailDrawer({ evidence, onClose }: { evidence: Evidence | null; onClose: () => void }) {
  return (
    <Modal open={!!evidence} onOpenChange={(o) => !o && onClose()} side="right" wide title={evidence ? `${evidence.id} — ${evidence.reference}` : ''} description="Evidence detail">
      {evidence && (
        <div className="space-y-5">
          <section><h3 className="h-section mb-2">Exact quotation</h3><p className="rounded-md border border-dashed border-line bg-slate-50 p-3 text-sm text-muted">{evidence.quotation}</p></section>
          <section><h3 className="h-section mb-2">Validation</h3>
            <div className="space-y-2 rounded-md border border-line p-3 text-sm">
              {([['Exact quotation verification', evidence.quotationCheck], ['Source and version verification', evidence.sourceCheck], ['Legal interpretation review', evidence.interpretationReview]] as const).map(([l, s]) => <div key={l} className="flex items-center justify-between gap-2"><span>{l}</span><StatusBadge status={s} /></div>)}
            </div>
            <Disclaimer className="mt-2">A verified quotation only shows the text matches the source. It does not show that the legal interpretation is correct.</Disclaimer>
          </section>
          <dl className="grid grid-cols-2 gap-3">
            <div><dt className="meta">Jurisdiction</dt><dd><JurisdictionBadge name={evidence.jurisdiction} /></dd></div>
            <KV k="Document" v={evidence.document} /><KV k="Provision reference" v={evidence.reference} /><KV k="Document version" v={evidence.version} /><KV k="Page number" v={String(evidence.page)} /><KV k="Source URL" v={evidence.sourceUrl} />
            <div className="col-span-2"><KV k="Claim supported" v={evidence.claim} /></div><div className="col-span-2"><KV k="Associated obligation" v={evidence.obligation} /></div><KV k="Associated conflict" v={evidence.conflictId} />
          </dl>
          <section><h3 className="h-section mb-2">Validation history</h3>
            <ol className="space-y-2 border-l border-line pl-4 text-sm">{evidence.history.map((h) => <li key={h.date + h.event}><p>{h.event}</p><p className="meta">{h.date} · {h.actor}</p></li>)}</ol>
          </section>
        </div>
      )}
    </Modal>
  );
}
