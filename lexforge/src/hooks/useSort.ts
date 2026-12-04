import { useMemo, useState } from 'react';
export function useSort<T>(rows: T[], getters: Record<string, (r: T) => string | number>) {
  const [key, setKey] = useState<string | null>(null);
  const [dir, setDir] = useState<'asc' | 'desc'>('asc');
  const sorted = useMemo(() => {
    if (!key || !getters[key]) return rows;
    const g = getters[key];
    return [...rows].sort((a, b) => (g(a) > g(b) ? 1 : g(a) < g(b) ? -1 : 0) * (dir === 'asc' ? 1 : -1));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, key, dir]);
  const toggle = (k: string) => { if (k === key) setDir(dir === 'asc' ? 'desc' : 'asc'); else { setKey(k); setDir('asc'); } };
  return { sorted, key, dir, toggle };
}
