import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { activityOverTime, classificationDistribution, corpusCoverage, issuesByJurisdiction } from '@/data/dashboard';

function ChartCard({ title, children, desc }: { title: string; desc: string; children: React.ReactNode }) {
  return (
    <section className="card p-4" aria-label={title}>
      <h3 className="h-section">{title}</h3><p className="meta mb-3">{desc}</p>
      <div className="h-56">{children}</div>
    </section>
  );
}
const axis = { fontSize: 12, fill: '#64748B' };

export function DashboardCharts() {
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <ChartCard title="Regulatory issues by jurisdiction" desc="Example issues awaiting review">
        <ResponsiveContainer><BarChart data={issuesByJurisdiction}><CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} /><XAxis dataKey="name" tick={axis} /><YAxis allowDecimals={false} tick={axis} /><Tooltip /><Bar dataKey="issues" fill="#2563EB" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer>
      </ChartCard>
      <ChartCard title="Analysis activity over time" desc="Demo analysis runs per month">
        <ResponsiveContainer><LineChart data={activityOverTime}><CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} /><XAxis dataKey="month" tick={axis} /><YAxis allowDecimals={false} tick={axis} /><Tooltip /><Line type="monotone" dataKey="runs" stroke="#0D9488" strokeWidth={2} dot={{ r: 3 }} /></LineChart></ResponsiveContainer>
      </ChartCard>
      <ChartCard title="Conflict classification distribution" desc="Example classifications, not verified findings">
        <ResponsiveContainer><PieChart><Pie data={classificationDistribution} dataKey="value" nameKey="name" innerRadius={45} outerRadius={80} paddingAngle={2}>{classificationDistribution.map((d) => <Cell key={d.name} fill={d.color} />)}</Pie><Tooltip /><Legend wrapperStyle={{ fontSize: 12 }} /></PieChart></ResponsiveContainer>
      </ChartCard>
      <ChartCard title="Legal corpus coverage" desc="Illustrative % of topics with ingested provisions">
        <ResponsiveContainer><BarChart data={corpusCoverage} layout="vertical" margin={{ left: 20 }}><CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} /><XAxis type="number" domain={[0, 100]} tick={axis} unit="%" /><YAxis type="category" dataKey="name" tick={axis} width={90} /><Tooltip /><Bar dataKey="coverage" fill="#0D9488" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer>
      </ChartCard>
    </div>
  );
}
