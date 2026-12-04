import { Link, useParams } from 'react-router-dom';
import { PageHeader } from '@/components/common/PageHeader';
import { StatCard } from '@/components/common/StatCard';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Disclaimer, LEGAL_NOTE } from '@/components/common/Disclaimer';
import { conflicts } from '@/data/conflicts';

export default function AnalysisResult() {
  const { id } = useParams();
  return (
    <>
      <PageHeader title={`Analysis ${id ?? ''}`} description="International Doctor Access — demo result built from mock data." />
      <Disclaimer tone="warn" className="mb-4">This is a simulated result. No legal research was performed. {LEGAL_NOTE}</Disclaimer>
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Example issues" value={conflicts.length} /><StatCard label="Awaiting review" value={conflicts.filter((c) => c.reviewStatus !== 'Reviewed').length} accent="warn" />
        <StatCard label="Evidence records linked" value={8} accent="ok" /><StatCard label="Policies drafted" value={7} accent="brand" />
      </div>
      <section className="card divide-y divide-line">
        <h2 className="h-section p-4">Issues to investigate</h2>
        {conflicts.map((c) => (
          <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 p-4 text-sm"><div><p className="font-medium">{c.issue}</p><p className="meta">{c.id}</p></div><StatusBadge status={c.classification} /></div>
        ))}
      </section>
      <div className="mt-6 flex flex-wrap gap-3 text-sm">
        {[['/conflicts', 'Open conflict matrix'], ['/evidence', 'Inspect evidence'], ['/architecture', 'View architecture controls'], ['/reports', 'Open reports']].map(([to, l]) => <Link key={to} to={to} className="rounded-md border border-line bg-white px-3 py-2 font-medium text-brand hover:bg-slate-50">{l}</Link>)}
      </div>
    </>
  );
}
