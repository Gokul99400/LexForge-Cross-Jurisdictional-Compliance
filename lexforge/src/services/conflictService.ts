import { conflicts } from '@/data/conflicts';
import { delay } from './_delay';
export const conflictService = { list: () => delay(conflicts) };
