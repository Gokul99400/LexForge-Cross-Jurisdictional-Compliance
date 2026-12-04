import { useMemo, useState } from 'react';
import { Download, Eye, Printer } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { Button } from '@/components/common/Button';
import { DataTable } from '@/components/common/DataTable';
import { SearchFilter } from '@/components/common/SearchFilter';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { ErrorState, LoadingState } from '@/components/common/States';
import { ReportPreview } from '@/components/common/ReportPreview';
import { useAsync } from '@/hooks/useAsync';
import { useToast } from '@/hooks/useToast';
import { reportService } from '@/services/reportService';
import { downloadText } from '@/utils/download';
import type { ReportRecord } from '@/types';

export default function Reports() {
  const { data, loading, error, reload } = useAsync(reportService.list);
  const [search, setSearch] = useState(''); const [jur, setJur] = useState('All'); const [status, setStatus] = useState('All');
  const [open, setOpen] = useState<ReportRecord | null>(null);
  const toast = useToast();
  const rows = useMemo(() => (data ?? []).filter((r) => (jur === 'All' || r.jurisdiction.includes(jur)) && (status === 'All' || r.status === status) && `${r.id} ${r.title}`.toLowerCase().includes(search.toLowerCase())), [data, search, jur, status]);
  if (loading) return <LoadingState label="Loading reports" />;
  if (error || !data) return <ErrorState message={error ?? 'No data'} onRetry={reload} />;
  const download = (r: ReportRecord) => { downloadText(`${r.id}.txt`, `${r.title}\n${r.id} · ${r.date}\n\nDemo report summary generated from mock data. Use "Print / Save as PDF" in the report view for the full layout.\n\nLexForge provides preliminary compliance-engineering analysis. It is not a substitute for professional legal advice.\n`); toast(`${r.id} summary downloaded`); };

  if (open) return (
    <>
      <div className="no-print mb-4 flex flex-wrap justify-between gap-2"><Button variant="ghost" onClick={() => setOpen(null)}>← All reports</Button><Button onClick={() => window.print()}><Printer className="h-4 w-4" /> Print / Save as PDF</Button></div>
      <div className="card print-area mx-auto max-w-3xl p-6 sm:p-8"><ReportPreview report={open} /></div>
    </>
  );
  return (
    <>
      <PageHeader title="Regulatory Analysis Reports" description="Review and export completed analysis reports." />
      <SearchFilter search={search} onSearch={setSearch} placeholder="Search reports…" filters={[
        { id: 'rp-jur', label: 'Jurisdiction', value: jur, options: ['India', 'European Union'], onChange: setJur },
        { id: 'rp-st', label: 'Status', value: status, options: ['Final Draft', 'In Review', 'Draft'], onChange: setStatus }]} />
      <DataTable<ReportRecord> caption="Reports" rows={rows} rowKey={(r) => r.id} columns={[
        { key: 'id', header: 'Report ID', sortValue: (r) => r.id, render: (r) => <span className="font-mono text-xs">{r.id}</span> },
        { key: 'title', header: 'Title', sortValue: (r) => r.title, render: (r) => <span className="font-medium">{r.title}</span> },
        { key: 'jur', header: 'Jurisdiction', render: (r) => <div className="flex gap-1">{r.jurisdiction.split(', ').map((j) => <JurisdictionBadge key={j} name={j} />)}</div> },
        { key: 'date', header: 'Date', sortValue: (r) => r.date, render: (r) => r.date },
        { key: 'st', header: 'Status', sortValue: (r) => r.status, render: (r) => <StatusBadge status={r.status} /> },
        { key: 'act', header: 'Actions', render: (r) => <div className="flex gap-1"><Button size="sm" variant="secondary" onClick={() => setOpen(r)}><Eye className="h-3.5 w-3.5" /> View report</Button><Button size="sm" variant="ghost" aria-label={`Download ${r.id}`} onClick={() => download(r)}><Download className="h-4 w-4" /></Button></div> },
      ]} />
    </>
  );
}
