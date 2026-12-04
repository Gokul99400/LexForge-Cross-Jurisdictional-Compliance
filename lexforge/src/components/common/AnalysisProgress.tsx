import { CheckCircle2, Circle, Loader2 } from 'lucide-react';
import { analysisSteps } from '@/services/analysisService';
import { Disclaimer } from './Disclaimer';

export function AnalysisProgress({ step }: { step: number }) {
  return (
    <div className="mx-auto max-w-lg py-10" role="status" aria-live="polite">
      <div className="card p-6">
        <h2 className="text-lg font-semibold">Running demo analysis</h2>
        <p className="mb-4 text-sm text-muted">Simulated progress using mock data.</p>
        <ol className="space-y-3">
          {analysisSteps.map((s, i) => (
            <li key={s} className="flex items-center gap-3 text-sm">
              {i < step ? <CheckCircle2 className="h-4 w-4 text-ok" aria-hidden /> : i === step ? <Loader2 className="h-4 w-4 animate-spin text-brand" aria-hidden /> : <Circle className="h-4 w-4 text-slate-300" aria-hidden />}
              <span className={i > step ? 'text-muted' : ''}>{s}</span>
            </li>
          ))}
        </ol>
        <Disclaimer tone="warn" className="mt-5">No actual legal research or citation verification takes place in this frontend prototype.</Disclaimer>
      </div>
    </div>
  );
}
