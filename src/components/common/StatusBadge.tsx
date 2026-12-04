import { cn } from '@/utils/cn';

const tones: Record<string, string> = {
  Verified: 'ok', Completed: 'ok', Approved: 'ok', Reviewed: 'ok', Implemented: 'ok', 'No Conflict': 'ok', Added: 'ok',
  VERIFIED: 'ok', COMPLETED: 'ok', PENDING_REVIEW: 'warn', UPLOADED: 'brand', PROCESSING: 'brand', QUEUED: 'brand',
  FAILED: 'danger', ARCHIVED: 'neutral',
  'Needs Review': 'warn', Pending: 'warn', 'In Review': 'warn', 'Potential Conflict': 'warn', 'Potential Issue': 'warn', 'In Progress': 'brand', 'Requires review': 'warn', 'Final Draft': 'brand',
  Rejected: 'danger', REJECTED: 'danger', 'Direct Conflict': 'danger', Unresolved: 'danger',
  'Regulatory Tension': 'brand', Modified: 'brand', Planned: 'neutral', Draft: 'neutral', Unchanged: 'neutral', 'Not started': 'neutral',
};
const styles: Record<string, string> = {
  ok: 'bg-green-50 text-green-700 ring-green-600/20', warn: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  danger: 'bg-red-50 text-red-700 ring-red-600/20', brand: 'bg-blue-50 text-blue-700 ring-blue-600/20', neutral: 'bg-slate-100 text-slate-600 ring-slate-500/20',
};
export function StatusBadge({ status, className }: { status: string; className?: string }) {
  return <span className={cn('inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset', styles[tones[status] ?? 'neutral'], className)}>{status}</span>;
}
