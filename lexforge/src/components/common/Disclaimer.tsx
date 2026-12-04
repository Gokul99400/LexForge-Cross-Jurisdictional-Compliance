import { Info } from 'lucide-react';
import { cn } from '@/utils/cn';

export function Disclaimer({ children, tone = 'info', className }: { children: React.ReactNode; tone?: 'info' | 'warn'; className?: string }) {
  return (
    <div className={cn('flex gap-2 rounded-md border px-3 py-2 text-xs', tone === 'warn' ? 'border-amber-200 bg-amber-50 text-amber-800' : 'border-blue-100 bg-blue-50 text-blue-800', className)} role="note">
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden /> <div>{children}</div>
    </div>
  );
}
export const LEGAL_NOTE = 'LexForge provides preliminary compliance-engineering analysis. It is not a substitute for professional legal advice.';
