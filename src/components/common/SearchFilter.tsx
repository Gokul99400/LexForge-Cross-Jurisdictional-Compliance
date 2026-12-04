import { Search } from 'lucide-react';

export interface FilterDef { id: string; label: string; value: string; options: string[]; onChange: (v: string) => void }
export function SearchFilter({ search, onSearch, placeholder, filters = [] }: { search: string; onSearch: (v: string) => void; placeholder: string; filters?: FilterDef[] }) {
  return (
    <div className="mb-4 flex flex-col gap-2 sm:flex-row no-print">
      <div className="relative flex-1">
        <label htmlFor="search-filter" className="sr-only">Search</label>
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" aria-hidden />
        <input id="search-filter" className="input pl-9" value={search} onChange={(e) => onSearch(e.target.value)} placeholder={placeholder} />
      </div>
      {filters.map((f) => (
        <div key={f.id}>
          <label htmlFor={f.id} className="sr-only">{f.label}</label>
          <select id={f.id} className="input sm:w-48" value={f.value} onChange={(e) => f.onChange(e.target.value)}>
            <option value="All">{f.label}: All</option>
            {f.options.map((o) => <option key={o}>{o}</option>)}
          </select>
        </div>
      ))}
    </div>
  );
}
