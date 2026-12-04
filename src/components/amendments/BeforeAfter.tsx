import { StatusBadge } from '@/components/common/StatusBadge';
import type { ImpactItem } from '@/types';

export function BeforeAfter({ items }: { items: ImpactItem[] }) {
  return (
    <div className="card overflow-x-auto">
      <table className="w-full min-w-[640px] text-left text-sm">
        <caption className="sr-only">Before and after comparison</caption>
        <thead className="border-b border-line bg-slate-50 text-xs font-medium text-muted"><tr><th scope="col" className="px-4 py-3">Item</th><th scope="col" className="px-4 py-3">Before</th><th scope="col" className="px-4 py-3">After</th><th scope="col" className="px-4 py-3">Change</th></tr></thead>
        <tbody className="divide-y divide-line">{items.map((i) => (
          <tr key={i.area + i.item}><td className="px-4 py-3"><p className="font-medium">{i.item}</p><p className="meta">{i.area}</p></td><td className="px-4 py-3 text-muted">{i.before}</td><td className="px-4 py-3">{i.after}</td><td className="px-4 py-3"><StatusBadge status={i.change} /></td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}
