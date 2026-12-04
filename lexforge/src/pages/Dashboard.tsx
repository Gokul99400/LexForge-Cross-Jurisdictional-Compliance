import { useNavigate } from 'react-router-dom';
import { Building2, CheckCircle2, FilePlus2, FlaskConical, GitCompareArrows, Plus } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { StatCard } from '@/components/common/StatCard';
import { Button } from '@/components/common/Button';
import { DataTable } from '@/components/common/DataTable';
import { StatusBadge } from '@/components/common/StatusBadge';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { Disclaimer, LEGAL_NOTE } from '@/components/common/Disclaimer';
import { DashboardCharts } from '@/components/dashboard/DashboardCharts';
import { activity, recentAnalyses, stats } from '@/data/dashboard';
import { useToast } from '@/hooks/useToast';
import type { ActivityEvent, AnalysisRecord } from '@/types';

const icons = { upload: FilePlus2, check: CheckCircle2, analysis: FlaskConical, amend: GitCompareArrows };

export default function Dashboard() {
  const navigate = useNavigate();
  const toast = useToast();
  return (
    <>
      <PageHeader title="Regulatory Intelligence Overview" description="Monitor cross-jurisdictional regulatory analysis for MediBridge Healthcare."
        actions={<Button onClick={() => navigate('/feature-analysis')}><Plus className="h-4 w-4" /> New Analysis</Button>} />
      <Disclaimer tone="warn" className="mb-4">All figures on this page are fictional demonstration data. {LEGAL_NOTE}</Disclaimer>
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
        {stats.map((s, i) => <StatCard key={s.label} {...s} accent={i === 3 ? 'warn' : i === 5 ? 'danger' : i === 4 ? 'ok' : 'brand'} />)}
      </div>
      <DashboardCharts />
      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <section className="xl:col-span-2" aria-label="Recent analyses">
          <h2 className="h-section mb-3">Recent analyses</h2>
          <DataTable<AnalysisRecord> caption="Recent analyses" rows={recentAnalyses} rowKey={(r) => r.id}
            columns={[
              { key: 'id', header: 'Analysis ID', render: (r) => <span className="font-mono text-xs">{r.id}</span>, sortValue: (r) => r.id },
              { key: 'feature', header: 'Product feature', render: (r) => <span className="font-medium">{r.feature}</span>, sortValue: (r) => r.feature },
              { key: 'jur', header: 'Jurisdiction', render: (r) => <div className="flex gap-1">{r.jurisdiction.split(', ').map((j) => <JurisdictionBadge key={j} name={j} />)}</div> },
              { key: 'date', header: 'Date', render: (r) => r.date, sortValue: (r) => r.date },
              { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} />, sortValue: (r) => r.status },
              { key: 'action', header: 'Action', render: (r) => <Button size="sm" variant="secondary" onClick={() => r.status === 'Completed' ? navigate(`/feature-analysis/result/${r.id}`) : toast(`${r.id} is not finished — only completed demo analyses have a result page`, 'info')}>View</Button> },
            ]} />
        </section>
        <div className="space-y-6">
          <section className="card p-4" aria-label="Recent activity">
            <h2 className="h-section mb-3">Recent activity</h2>
            <ul className="space-y-3">
              {activity.map((a: ActivityEvent) => { const I = icons[a.icon]; return (
                <li key={a.id} className="flex gap-3 text-sm"><span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-100 text-brand"><I className="h-3.5 w-3.5" aria-hidden /></span><div><p>{a.text}</p><p className="meta">{a.time}</p></div></li>
              ); })}
            </ul>
          </section>
          <section className="card p-4" aria-label="Project overview">
            <div className="mb-2 flex items-center gap-2"><Building2 className="h-4 w-4 text-teal" aria-hidden /><h2 className="h-section">MediBridge International Healthcare</h2></div>
            <p className="text-sm text-muted">Healthcare technology company operating in India and the European Union. Scenario: authorised doctors in Germany access patient records stored in India.</p>
            <div className="mt-3 flex gap-1"><JurisdictionBadge name="India" /><JurisdictionBadge name="European Union" /><JurisdictionBadge name="Germany" /></div>
          </section>
        </div>
      </div>
    </>
  );
}
