import { components, edges } from '@/data/architecture';
import { delay } from './_delay';
export const architectureService = { get: () => delay({ components, edges }, 250) };
