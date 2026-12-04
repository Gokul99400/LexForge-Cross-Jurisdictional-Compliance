import { Disclaimer, LEGAL_NOTE } from './Disclaimer';
import { conflicts } from '@/data/conflicts';
import { evidence } from '@/data/evidence';
import { policies } from '@/data/policies';
import { StatusBadge } from './StatusBadge';
import type { ReportRecord } from '@/types';

const S = ({ n, t, children }: { n: number; t: string; children: React.ReactNode }) => <section className="break-inside-avoid"><h3 className="h-section mb-1">{n}. {t}</h3><div className="text-sm text-muted">{children}</div></section>;

export function ReportPreview({ report }: { report: ReportRecord }) {
  return (
    <article className="print-area space-y-5 p-1">
      <header className="border-b border-line pb-3"><p className="meta">{report.id} · {report.date} · {report.status}</p><h2 className="text-xl font-semibold">{report.title}</h2><p className="meta">Demo report generated from mock data</p></header>
      <S n={1} t="Executive summary">Example analysis of a feature allowing authorised doctors in Germany to access patient records stored in India. Findings are illustrative issues for investigation, not verified legal conclusions.</S>
      <S n={2} t="Feature description">{report.feature}: remote access by authorised doctors for international consultation and continuity of care.</S>
      <S n={3} t="Jurisdiction scope">{report.jurisdiction}</S>
      <S n={4} t="Legal provisions"><ul className="list-disc pl-5">{Array.from(new Set(conflicts.flatMap((c) => c.provisions))).map((p) => <li key={p}>{p}</li>)}</ul></S>
      <S n={5} t="Verified evidence"><ul className="list-disc pl-5">{evidence.filter((e) => e.quotationCheck === 'Verified').map((e) => <li key={e.id}>{e.id} — {e.reference} (quotation verified; interpretation {e.interpretationReview.toLowerCase()})</li>)}</ul></S>
      <S n={6} t="Extracted obligations"><ul className="list-disc pl-5">{evidence.map((e) => <li key={e.id}>{e.obligation}</li>)}</ul></S>
      <S n={7} t="Conflict matrix"><ul className="space-y-1">{conflicts.map((c) => <li key={c.id} className="flex flex-wrap items-center gap-2">{c.issue} <StatusBadge status={c.classification} /></li>)}</ul></S>
      <S n={8} t="Architecture recommendations">Gate doctor access on a recorded legal basis, log every cross-border read, encrypt data at rest and in transit, keep the primary store in India.</S>
      <S n={9} t="Compliance policies"><ul className="list-disc pl-5">{policies.map((p) => <li key={p.id}>{p.name} ({p.status})</li>)}</ul></S>
      <S n={10} t="Unresolved questions"><ul className="list-disc pl-5">{Array.from(new Set(conflicts.flatMap((c) => c.missingFacts))).slice(0, 6).map((m) => <li key={m}>{m}</li>)}</ul></S>
      <S n={11} t="Amendment impact">A simulated retention change affects the Data Lifecycle Service, two policies and three tests. Simulated only — not real law.</S>
      <S n={12} t="Legal disclaimer"><Disclaimer>{LEGAL_NOTE}</Disclaimer></S>
    </article>
  );
}
