import { useMemo, useState } from 'react';
import { Button } from '@/components/common/Button';
import { PageHeader } from '@/components/common/PageHeader';
import { StatCard } from '@/components/common/StatCard';
import { DataTable } from '@/components/common/DataTable';
import { SearchFilter } from '@/components/common/SearchFilter';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { Disclaimer } from '@/components/common/Disclaimer';
import { ErrorState, LoadingState } from '@/components/common/States';
import { ConflictDetailDrawer } from '@/components/conflicts/ConflictDetailDrawer';
import { useAsync } from '@/hooks/useAsync';
import { conflictService } from '@/services/conflictService';
import type { Classification, Conflict } from '@/types';

const classes: Classification[] = ['Direct Conflict', 'Potential Conflict', 'Regulatory Tension', 'No Conflict'];
const accents = { 'Direct Conflict': 'danger', 'Potential Conflict': 'warn', 'Regulatory Tension': 'brand', 'No Conflict': 'ok' } as const;

export default function ConflictMatrix() {
  const { data, loading, error, reload } = useAsync(conflictService.list);
  const [search, setSearch] = useState(''); const [jur, setJur] = useState('All'); const [cls, setCls] = useState('All'); const [rev, setRev] = useState('All');
  const [open, setOpen] = useState<Conflict | null>(null);
  const rows = useMemo(() => (data ?? []).filter((c) => (jur === 'All' || c.jurisdictionA === jur || c.jurisdictionB === jur) && (cls === 'All' || c.classification === cls) && (rev === 'All' || c.reviewStatus === rev) && `${c.id} ${c.issue}`.toLowerCase().includes(search.toLowerCase())), [data, search, jur, cls, rev]);
  if (loading) return <LoadingState label="Loading conflict matrix" />;
  if (error || !data) return <ErrorState message={error ?? 'No data'} onRetry={reload} />;
  return (
    <>
      <PageHeader title="Regulatory Conflict Matrix" description="Compare legal obligations across jurisdictions." />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">{classes.map((c) => <StatCard key={c} label={c === 'Direct Conflict' ? 'Direct Conflicts' : c === 'Potential Conflict' ? 'Potential Conflicts' : c === 'Regulatory Tension' ? 'Regulatory Tensions' : 'No Conflict'} value={data.filter((d) => d.classification === c).length} accent={accents[c]} />)}</div>
      <Disclaimer tone="warn" className="mb-4">These are example issues for investigation, not verified legal findings. Every classification needs human legal review.</Disclaimer>
      <SearchFilter search={search} onSearch={setSearch} placeholder="Search by issue or ID…" filters={[
        { id: 'cf-jur', label: 'Jurisdiction', value: jur, options: ['India', 'European Union'], onChange: setJur },
        { id: 'cf-cls', label: 'Classification', value: cls, options: classes, onChange: setCls },
        { id: 'cf-rev', label: 'Review status', value: rev, options: ['Potential Issue', 'Needs Review', 'Unresolved', 'Reviewed'], onChange: setRev }]} />
      <DataTable<Conflict> caption="Regulatory conflict matrix" rows={rows} rowKey={(r) => r.id} onRowClick={setOpen} columns={[
        { key: 'id', header: 'Conflict ID', sortValue: (r) => r.id, render: (r) => <span className="font-mono text-xs">{r.id}</span> },
        { key: 'issue', header: 'Regulatory issue', sortValue: (r) => r.issue, render: (r) => <span className="font-medium">{r.issue}</span> },
        { key: 'a', header: 'Jurisdiction A', render: (r) => <JurisdictionBadge name={r.jurisdictionA} /> },
        { key: 'b', header: 'Jurisdiction B', render: (r) => <JurisdictionBadge name={r.jurisdictionB} /> },
        { key: 'cls', header: 'Classification', sortValue: (r) => r.classification, render: (r) => <StatusBadge status={r.classification} /> },
        { key: 'rev', header: 'Review status', sortValue: (r) => r.reviewStatus, render: (r) => <StatusBadge status={r.reviewStatus} /> },
        { key: 'act', header: 'Action', render: (r) => <Button size="sm" variant="secondary" onClick={(e) => { e.stopPropagation(); setOpen(r); }}>Details</Button> },
      ]} />
      <ConflictDetailDrawer conflict={open} onClose={() => setOpen(null)} />
    </>
  );
}
