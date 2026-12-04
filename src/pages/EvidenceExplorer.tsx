import { useMemo, useState } from 'react';
import { Button } from '@/components/common/Button';
import { PageHeader } from '@/components/common/PageHeader';
import { StatCard } from '@/components/common/StatCard';
import { DataTable } from '@/components/common/DataTable';
import { SearchFilter } from '@/components/common/SearchFilter';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { ErrorState, LoadingState } from '@/components/common/States';
import { EvidenceDetailDrawer } from '@/components/evidence/EvidenceDetailDrawer';
import { useAsync } from '@/hooks/useAsync';
import { evidenceService } from '@/services/evidenceService';
import type { Evidence } from '@/types';

export default function EvidenceExplorer() {
  const { data, loading, error, reload } = useAsync(evidenceService.list);
  const [search, setSearch] = useState(''); const [jur, setJur] = useState('All'); const [status, setStatus] = useState('All');
  const [open, setOpen] = useState<Evidence | null>(null);
  const rows = useMemo(() => (data ?? []).filter((e) => (jur === 'All' || e.jurisdiction === jur) && (status === 'All' || e.quotationCheck === status) && `${e.id} ${e.claim} ${e.reference} ${e.document}`.toLowerCase().includes(search.toLowerCase())), [data, search, jur, status]);
  if (loading) return <LoadingState label="Loading evidence" />;
  if (error || !data) return <ErrorState message={error ?? 'No data'} onRetry={reload} />;
  return (
    <>
      <PageHeader title="Legal Evidence Explorer" description="Inspect statutory provisions supporting regulatory findings." />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Total evidence records" value={data.length} />
        <StatCard label="Verified quotations" value={data.filter((e) => e.quotationCheck === 'Verified').length} accent="ok" />
        <StatCard label="Pending legal reviews" value={data.filter((e) => e.interpretationReview === 'Pending').length} accent="warn" />
        <StatCard label="Rejected quotations" value={data.filter((e) => e.quotationCheck === 'Rejected').length} accent="danger" />
      </div>
      <SearchFilter search={search} onSearch={setSearch} placeholder="Search evidence, claims, provisions…" filters={[
        { id: 'ev-jur', label: 'Jurisdiction', value: jur, options: ['India', 'European Union'], onChange: setJur },
        { id: 'ev-st', label: 'Quotation status', value: status, options: ['Verified', 'Pending', 'Rejected'], onChange: setStatus }]} />
      <DataTable<Evidence> caption="Evidence records" rows={rows} rowKey={(r) => r.id} onRowClick={setOpen} columns={[
        { key: 'id', header: 'Evidence ID', sortValue: (r) => r.id, render: (r) => <span className="font-mono text-xs">{r.id}</span> },
        { key: 'jur', header: 'Jurisdiction', sortValue: (r) => r.jurisdiction, render: (r) => <JurisdictionBadge name={r.jurisdiction} /> },
        { key: 'doc', header: 'Document', render: (r) => r.document },
        { key: 'ref', header: 'Provision reference', render: (r) => <span className="text-xs">{r.reference}</span> },
        { key: 'claim', header: 'Claim supported', render: (r) => <p className="max-w-xs text-xs">{r.claim}</p> },
        { key: 'val', header: 'Validation status', sortValue: (r) => r.quotationCheck, render: (r) => <div className="space-y-1 text-xs"><div className="flex items-center gap-1">Quote <StatusBadge status={r.quotationCheck} /></div><div className="flex items-center gap-1">Interpretation <StatusBadge status={r.interpretationReview} /></div></div> },
        { key: 'act', header: 'Action', render: (r) => <Button size="sm" variant="secondary" onClick={(e) => { e.stopPropagation(); setOpen(r); }}>Open</Button> },
      ]} />
      <EvidenceDetailDrawer evidence={open} onClose={() => setOpen(null)} />
    </>
  );
}
