import { useState } from 'react';
import { Link2 } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { Button } from '@/components/common/Button';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { Disclaimer } from '@/components/common/Disclaimer';
import { ErrorState, LoadingState } from '@/components/common/States';
import { ArchitectureCanvas, kindStyle } from '@/components/architecture/ArchitectureCanvas';
import { useAsync } from '@/hooks/useAsync';
import { architectureService } from '@/services/architectureService';

const List = ({ title, items }: { title: string; items: string[] }) => <section><h3 className="h-section mb-1 text-sm">{title}</h3>{items.length ? <ul className="list-disc space-y-0.5 pl-5 text-sm text-muted">{items.map((i) => <li key={i}>{i}</li>)}</ul> : <p className="text-sm text-muted">None linked.</p>}</section>;

export default function ArchitectureDesigner() {
  const { data, loading, error, reload } = useAsync(architectureService.get);
  const [sel, setSel] = useState<string | null>(null);
  const [showEvidence, setShowEvidence] = useState(true);
  if (loading) return <LoadingState label="Loading architecture" />;
  if (error || !data) return <ErrorState message={error ?? 'No data'} onRetry={reload} />;
  const node = data.components.find((c) => c.id === sel);
  return (
    <>
      <PageHeader title="Compliance Architecture Designer" description="Translate verified legal obligations into engineering controls."
        actions={<Button variant={showEvidence ? 'primary' : 'secondary'} aria-pressed={showEvidence} onClick={() => setShowEvidence(!showEvidence)}><Link2 className="h-4 w-4" /> Show evidence links</Button>} />
      <Disclaimer className="mb-4">Illustrative sample architecture. Click a component to see its requirements; drag to rearrange. Export downloads the diagram as JSON.</Disclaimer>
      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        <ArchitectureCanvas components={data.components} edges={data.edges} selectedId={sel} onSelect={setSel} showEvidence={showEvidence} />
        <aside className="card max-h-[560px] space-y-4 overflow-y-auto p-4" aria-label="Component details">
          {node ? (
            <>
              <div><p className="meta">{kindStyle[node.kind].label}</p><h2 className="text-base font-semibold">{node.label}</h2><p className="mt-1 text-sm text-muted">{node.purpose}</p></div>
              <div className="flex flex-wrap items-center gap-2"><StatusBadge status={node.status} />{node.jurisdictions.map((j) => <JurisdictionBadge key={j} name={j} />)}</div>
              <List title="Engineering requirements" items={node.requirements} /><List title="Related obligations" items={node.obligations} /><List title="Supporting evidence IDs" items={node.evidenceIds} /><List title="Test cases" items={node.tests} />
            </>
          ) : (
            <div><h2 className="h-section">Select a component</h2><p className="mt-1 text-sm text-muted">Details appear here. Legend:</p>
              <ul className="mt-3 space-y-2">{Object.values(kindStyle).map((k) => <li key={k.label} className="flex items-center gap-2 text-sm"><span className={`h-3 w-3 rounded border ${k.cls}`} />{k.label}</li>)}</ul>
              <p className="mt-4 text-sm text-muted">Main flow: Patient Application → API Gateway → Authentication and Authorisation → Patient Data Service → Regional Storage → Controlled Doctor Access.</p></div>
          )}
        </aside>
      </div>
    </>
  );
}
