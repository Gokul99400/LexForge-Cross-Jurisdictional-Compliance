import type { ReactNode } from 'react';
import { BookCheck, GitCompareArrows, Network, Scale, ShieldCheck } from 'lucide-react';

const features = [
  {
    icon: BookCheck,
    title: 'Evidence-backed legal research',
    description: 'Anchor every compliance claim to verified statutory provisions, versions, and source URLs.',
  },
  {
    icon: GitCompareArrows,
    title: 'Cross-jurisdictional conflict analysis',
    description: 'Detect direct conflicts and regulatory tensions across India, EU, and regional healthcare mandates.',
  },
  {
    icon: Network,
    title: 'Legal-to-engineering traceability',
    description: 'Translate statutory obligations directly into system architecture controls, policies, and verification tests.',
  },
];

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-canvas lg:grid lg:grid-cols-12">
      <section className="relative flex flex-col justify-between overflow-hidden bg-sidebar px-6 py-8 text-slate-200 sm:px-10 lg:col-span-5 lg:px-12 lg:py-12">
        <div
          aria-hidden
          className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-brand/20 blur-3xl"
        />
        <div
          aria-hidden
          className="pointer-events-none absolute -bottom-24 -left-20 h-72 w-72 rounded-full bg-teal/20 blur-3xl"
        />

        <div className="relative z-10">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand text-white shadow-sm">
              <Scale className="h-5 w-5" aria-hidden />
            </span>
            <div>
              <p className="text-lg font-semibold tracking-wider text-white">LEXFORGE</p>
              <p className="text-xs text-slate-400">Cross-Jurisdictional Regulatory Conflict Resolver</p>
            </div>
          </div>

          <div className="mt-10 lg:mt-14">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-teal/30 bg-teal/15 px-3 py-1 text-xs font-medium text-teal-300">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
              MediBridge International Healthcare
            </span>
            <h1 className="mt-4 text-2xl font-semibold leading-tight text-white sm:text-3xl">
              From Legal Evidence to Engineering Decisions.
            </h1>
            <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-300">
              Unify legal compliance review and software architecture engineering in one auditable workspace built for regulated healthcare operations.
            </p>
          </div>

          <ul className="mt-8 space-y-5 lg:mt-10">
            {features.map(({ icon: Icon, title, description }) => (
              <li key={title} className="flex items-start gap-3.5">
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-teal-300">
                  <Icon className="h-4 w-4" aria-hidden />
                </span>
                <div>
                  <p className="text-sm font-medium text-white">{title}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-slate-400">{description}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <div className="relative z-10 mt-10 border-t border-white/10 pt-5 text-xs text-slate-400">
          <p>Enterprise Regulatory Intelligence Platform · Role-enforced session security</p>
        </div>
      </section>

      <main className="flex items-center justify-center px-4 py-10 sm:px-8 lg:col-span-7 lg:px-12">
        <div className="w-full max-w-md">{children}</div>
      </main>
    </div>
  );
}
