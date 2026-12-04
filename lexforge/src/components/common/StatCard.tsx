import { cn } from '@/utils/cn';

export function StatCard({ label, value, hint, accent }: { label: string; value: string | number; hint?: string; accent?: 'danger' | 'warn' | 'ok' | 'brand' }) {
  const bar = { danger: 'bg-danger', warn: 'bg-warn', ok: 'bg-ok', brand: 'bg-brand' }[accent ?? 'brand'];
  return (
    <div className="card relative overflow-hidden p-4">
      <span className={cn('absolute inset-y-0 left-0 w-1', bar)} aria-hidden />
      <p className="meta">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="meta mt-1">{hint}</p>}
    </div>
  );
}
