import { Globe2 } from 'lucide-react';

const codes: Record<string, string> = { India: 'IN', 'European Union': 'EU', Germany: 'DE' };
export function JurisdictionBadge({ name }: { name: string }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-line bg-slate-50 px-1.5 py-0.5 text-xs font-medium text-ink">
      <Globe2 className="h-3 w-3 text-teal" aria-hidden /> <span aria-hidden>{codes[name] ?? name}</span><span className="sr-only">{name}</span>
    </span>
  );
}
