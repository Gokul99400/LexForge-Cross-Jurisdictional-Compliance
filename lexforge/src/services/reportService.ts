import { reports } from '@/data/reports';
import { delay } from './_delay';
export const reportService = { list: () => delay(reports) };
