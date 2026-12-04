import type { FeatureInput } from '@/types';
import { delay } from './_delay';

export const analysisSteps = [
  'Validating feature intake',
  'Selecting legal corpus (demo)',
  'Matching provisions (simulated)',
  'Checking evidence status (simulated)',
  'Drafting issues for review (simulated)',
];

/**
 * DEMO: no legal research or citation verification happens here.
 * Replace with POST /analyses and poll GET /analyses/{id} on the FastAPI backend.
 */
export const analysisService = {
  async run(_input: FeatureInput, onStep: (i: number) => void): Promise<{ id: string }> {
    for (let i = 0; i < analysisSteps.length; i++) { onStep(i); await delay(null, 700); }
    return { id: 'AN-2026-009' };
  },
};
