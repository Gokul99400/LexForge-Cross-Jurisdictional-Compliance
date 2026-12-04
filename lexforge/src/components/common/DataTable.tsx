import type { ReactNode } from 'react';
import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react';
import { useSort } from '@/hooks/useSort';
import { EmptyState } from './States';

export interface Column<T> { key: string; header: string; render: (row: T) => ReactNode; sortValue?: (row: T) => string | number; className?: string }
interface Props<T> { rows: T[]; columns: Column<T>[]; rowKey: (r: T) => string; onRowClick?: (r: T) => void; caption: string; emptyTitle?: string }

export function DataTable<T>({ rows, columns, rowKey, onRowClick, caption, emptyTitle = 'No results' }: Props<T>) {
  const getters = Object.fromEntries(columns.filter((c) => c.sortValue).map((c) => [c.key, c.sortValue as (r: T) => string | number]));
  const { sorted, key, dir, toggle } = useSort(rows, getters);
  if (rows.length === 0) return <EmptyState title={emptyTitle} description="Try changing the search or filters." />;
  return (
    <div className="card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead className="border-b border-line bg-slate-50 text-xs font-medium text-muted">
            <tr>
              {columns.map((c) => (
                <th key={c.key} scope="col" className={`px-4 py-3 ${c.className ?? ''}`} aria-sort={key === c.key ? (dir === 'asc' ? 'ascending' : 'descending') : undefined}>
                  {c.sortValue ? (
                    <button className="inline-flex items-center gap-1 hover:text-ink" onClick={() => toggle(c.key)}>
                      {c.header}
                      {key === c.key ? (dir === 'asc' ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />) : <ChevronsUpDown className="h-3 w-3 opacity-50" />}
                    </button>
                  ) : c.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {sorted.map((r) => (
              <tr key={rowKey(r)} className={onRowClick ? 'cursor-pointer hover:bg-slate-50' : ''} onClick={onRowClick ? () => onRowClick(r) : undefined}>
                {columns.map((c) => <td key={c.key} className={`px-4 py-3 align-middle ${c.className ?? ''}`}>{c.render(r)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
