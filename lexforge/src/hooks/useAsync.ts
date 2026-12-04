import { useCallback, useEffect, useState } from 'react';

export function useAsync<T>(fn: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(() => {
    setLoading(true); setError(null);
    fn().then(setData).catch((e: unknown) => setError(e instanceof Error ? e.message : 'Something went wrong')).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(load, [load]);
  return { data, setData, error, loading, reload: load };
}
