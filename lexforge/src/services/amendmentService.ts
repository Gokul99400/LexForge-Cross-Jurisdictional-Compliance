import type { Amendment, ImpactReport } from '@/types';
import { delay } from './_delay';

/**
 * DEMO: builds a canned impact report from the entered simulation values.
 * It does NOT analyse law. Replace with POST /amendments/simulate on the backend.
 */
export const amendmentService = {
  simulate(a: Amendment): Promise<ImpactReport> {
    return delay({
      title: a.title,
      affectedObligations: ['OBL-A4 Define and enforce retention periods', 'OBL-B4 Erase data when purpose ends unless law requires retention'],
      affectedPolicies: ['Medical Record Retention Policy (POL-003)', 'Patient Rights Policy (POL-005)'],
      affectedComponents: ['Data Lifecycle Service', 'Regional Data Storage', 'Access Audit Logging'],
      requirementChanges: ['Retention window setting changes in the lifecycle rules', 'Erasure jobs reschedule to the new window', 'Audit log retention must cover the new window'],
      testsToRerun: ['Record erased at end of period', 'Legal hold blocks erasure', 'Replica region check'],
      humanReview: ['Legal reviewer confirms the simulated change is relevant', 'Data Protection Lead approves policy wording', 'Engineering lead signs off the configuration change'],
      comparison: [
        { area: 'Rule', item: 'Retention window', before: a.existingRule, after: a.proposedChange, change: 'Modified' },
        { area: 'Policy', item: 'Medical Record Retention Policy', before: 'Retention section references the existing window', after: 'Retention section updated to the new window', change: 'Modified' },
        { area: 'Policy', item: 'Patient Rights Policy', before: 'Erasure response references existing window', after: 'Wording to be reviewed against the new window', change: 'Requires review' },
        { area: 'Architecture', item: 'Data Lifecycle Service', before: 'Erase job after existing window', after: 'Erase job after new window', change: 'Modified' },
        { area: 'Architecture', item: 'Audit log retention', before: 'Not linked to record retention', after: 'New requirement: cover the new window', change: 'Added' },
        { area: 'Architecture', item: 'Regional Data Storage', before: 'Region-pinned in India', after: 'Region-pinned in India', change: 'Unchanged' },
      ],
    }, 900);
  },
};
