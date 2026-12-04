import { policies } from '@/data/policies';
import type { Policy } from '@/types';
import { delay } from './_delay';

let store: Policy[] = [...policies];
export const policyService = {
  list: () => delay(store),
  async save(p: Policy) { const next = { ...p, updated: new Date().toISOString().slice(0, 10) }; store = store.map((x) => (x.id === p.id ? next : x)); return delay(next, 300); },
};
