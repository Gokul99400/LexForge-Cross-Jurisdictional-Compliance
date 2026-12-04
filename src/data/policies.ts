import type { Policy } from '@/types';

const base = (purpose: string, tech: string): Record<string, string> => ({
  Purpose: purpose,
  Scope: 'Applies to MediBridge staff, contractors and systems that handle patient data in India and the European Union.',
  'Roles and responsibilities': 'Data Protection Lead owns this policy. Engineering implements controls. Legal reviews all changes before approval.',
  'Policy requirements': 'Requirements are derived from verified evidence records. Mandatory legal rights must not be removed or weakened for business convenience.',
  'Technical controls': tech,
  Exceptions: 'Exceptions need written approval from the Data Protection Lead and legal review. Each exception is time-limited and logged.',
  'Evidence references': 'See linked evidence IDs. Interpretation review status is shown in the Evidence Explorer.',
  'Review notes': 'DRAFT — requires legal review before use. This prototype does not provide legal advice.',
});
export const policies: Policy[] = [
  { id: 'POL-001', name: 'Patient Data Access Policy', jurisdictions: ['India', 'European Union'], status: 'Draft', updated: '2026-11-28', evidenceIds: ['EV-001', 'EV-003'], reviewStatus: 'Needs Review', sections: base('Define who may access patient records and under what conditions.', 'Role-based access, case-based doctor access, per-read legal basis check, access logging.') },
  { id: 'POL-002', name: 'International Data Transfer Policy', jurisdictions: ['India', 'European Union'], status: 'In Review', updated: '2026-11-27', evidenceIds: ['EV-001', 'EV-002'], reviewStatus: 'Potential Issue', sections: base('Set the conditions for cross-border access to patient data.', 'Transfer-mechanism registry, destination allow-list, cross-border read logging.') },
  { id: 'POL-003', name: 'Medical Record Retention Policy', jurisdictions: ['India', 'European Union'], status: 'Draft', updated: '2026-11-26', evidenceIds: ['EV-007', 'EV-008'], reviewStatus: 'Unresolved', sections: base('Define how long records are kept and when they are erased.', 'Per-record retention rules, legal-hold flag, scheduled erasure jobs.') },
  { id: 'POL-004', name: 'Data Security Policy', jurisdictions: ['India', 'European Union'], status: 'Approved', updated: '2026-11-20', evidenceIds: ['EV-004', 'EV-005'], reviewStatus: 'Reviewed', sections: base('Protect patient data against unauthorised access and loss.', 'Encryption at rest and in transit, MFA, key rotation, vulnerability management.') },
  { id: 'POL-005', name: 'Patient Rights Policy', jurisdictions: ['India', 'European Union'], status: 'In Review', updated: '2026-11-25', evidenceIds: ['EV-003', 'EV-006'], reviewStatus: 'Needs Review', sections: base('Describe how patient rights requests are received and answered.', 'Unified rights-request queue, identity check, deadline tracking, exception flags.') },
  { id: 'POL-006', name: 'Data Breach Response Policy', jurisdictions: ['India', 'European Union'], status: 'Draft', updated: '2026-11-24', evidenceIds: [], reviewStatus: 'Reviewed', sections: base('Describe how incidents are detected, assessed and reported.', 'Incident runbook with two notification tracks, evidence preservation, on-call rota.') },
  { id: 'POL-007', name: 'Doctor Authentication Policy', jurisdictions: ['Germany', 'European Union', 'India'], status: 'Draft', updated: '2026-11-29', evidenceIds: ['EV-004'], reviewStatus: 'Needs Review', sections: base('Verify the identity and authorisation of doctors before access.', 'MFA, licence verification record, session timeout, re-authentication for sensitive views.') },
];
