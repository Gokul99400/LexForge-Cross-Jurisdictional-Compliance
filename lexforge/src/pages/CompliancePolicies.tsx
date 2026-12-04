import { useState } from 'react';
import { Link2 } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { ErrorState, LoadingState } from '@/components/common/States';
import { PolicyEditor } from '@/components/policies/PolicyEditor';
import { useAsync } from '@/hooks/useAsync';
import { useToast } from '@/hooks/useToast';
import { policyService } from '@/services/policyService';
import type { Policy } from '@/types';

export default function CompliancePolicies() {
  const { data, setData, loading, error, reload } = useAsync(policyService.list);
  const [openId, setOpenId] = useState<string | null>(null);
  const toast = useToast();
  if (loading) return <LoadingState label="Loading policies" />;
  if (error || !data) return <ErrorState message={error ?? 'No data'} onRetry={reload} />;
  const open = data.find((p) => p.id === openId);
  const patch = (p: Policy) => setData(data.map((x) => (x.id === p.id ? p : x)));
  return (
    <>
      <PageHeader title="Compliance Policy Workspace" description="Manage technical and organisational policy drafts." />
      {open ? (
        <PolicyEditor policy={open} onBack={() => setOpenId(null)}
          onSave={async (p) => { patch(await policyService.save(p)); toast('Draft saved'); }}
          onSubmit={async (p) => { patch(await policyService.save({ ...p, status: 'In Review', reviewStatus: 'Needs Review' })); toast('Submitted for legal review (demo)'); }} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {data.map((p) => (
            <button key={p.id} onClick={() => setOpenId(p.id)} className="card flex flex-col gap-3 p-4 text-left transition-shadow hover:shadow-md" aria-label={`Open ${p.name}`}>
              <div className="flex items-start justify-between gap-2"><h2 className="text-sm font-semibold">{p.name}</h2><StatusBadge status={p.status} /></div>
              <div className="flex flex-wrap gap-1">{p.jurisdictions.map((j) => <JurisdictionBadge key={j} name={j} />)}</div>
              <dl className="grid grid-cols-2 gap-2 text-xs"><div><dt className="meta">Last updated</dt><dd>{p.updated}</dd></div><div><dt className="meta">Review status</dt><dd><StatusBadge status={p.reviewStatus} /></dd></div></dl>
              <p className="flex items-center gap-1 text-xs text-muted"><Link2 className="h-3 w-3" aria-hidden />{p.evidenceIds.length ? p.evidenceIds.join(', ') : 'No evidence linked'}</p>
            </button>
          ))}
        </div>
      )}
    </>
  );
}
