import type { LegalDocument, Provision } from '@/types';

// ILLUSTRATIVE DEMO DATA. Dates, versions and URLs must be confirmed against official sources before any real use.
export const documents: LegalDocument[] = [
  { id: 'DOC-001', name: 'Digital Personal Data Protection Act, 2023', jurisdiction: 'India', type: 'Statute', version: 'As enacted (to confirm)', effectiveDate: 'Phased commencement — verify notifications', publicationDate: '2023', status: 'Verified', provisions: 64, sourceUrl: 'https://www.meity.gov.in/', note: 'Demo record. Commencement of individual provisions must be checked against official notifications.' },
  { id: 'DOC-002', name: 'Digital Personal Data Protection Rules, 2025', jurisdiction: 'India', type: 'Subordinate legislation', version: 'Version to confirm', effectiveDate: 'Phased commencement — verify notifications', publicationDate: '2025', status: 'Needs Review', provisions: 42, sourceUrl: 'https://www.meity.gov.in/', note: 'Demo record. Applicability dates are not asserted by this prototype.' },
  { id: 'DOC-003', name: 'General Data Protection Regulation (EU) 2016/679', jurisdiction: 'European Union', type: 'Regulation', version: 'Consolidated text (to confirm)', effectiveDate: '2018-05-25', publicationDate: '2016-04-27', status: 'Verified', provisions: 80, sourceUrl: 'https://eur-lex.europa.eu/', note: 'Demo record. Confirm the consolidated version used for analysis.' },
];

const PLACEHOLDER = '[Illustrative placeholder — official provision text will be ingested from the source PDF by the backend. No statutory wording is reproduced here.]';
export const provisions: Provision[] = [
  { id: 'PRV-001', docId: 'DOC-001', reference: 'Section 16 (cross-border transfer) — reference to verify', page: 12, text: PLACEHOLDER, sourceUrl: 'https://www.meity.gov.in/', version: 'As enacted (to confirm)', effectiveDate: 'Verify notification', status: 'Needs Review' },
  { id: 'PRV-002', docId: 'DOC-001', reference: 'Section 8 (data fiduciary obligations) — reference to verify', page: 8, text: PLACEHOLDER, sourceUrl: 'https://www.meity.gov.in/', version: 'As enacted (to confirm)', effectiveDate: 'Verify notification', status: 'Verified' },
  { id: 'PRV-003', docId: 'DOC-002', reference: 'Rules on security safeguards — reference to verify', page: 14, text: PLACEHOLDER, sourceUrl: 'https://www.meity.gov.in/', version: 'Version to confirm', effectiveDate: 'Verify notification', status: 'Pending' },
  { id: 'PRV-004', docId: 'DOC-003', reference: 'Chapter V — Transfers to third countries (Arts. 44–49)', page: 61, text: PLACEHOLDER, sourceUrl: 'https://eur-lex.europa.eu/', version: 'Consolidated (to confirm)', effectiveDate: '2018-05-25', status: 'Verified' },
  { id: 'PRV-005', docId: 'DOC-003', reference: 'Article 9 — Special categories of personal data', page: 38, text: PLACEHOLDER, sourceUrl: 'https://eur-lex.europa.eu/', version: 'Consolidated (to confirm)', effectiveDate: '2018-05-25', status: 'Verified' },
  { id: 'PRV-006', docId: 'DOC-003', reference: 'Article 32 — Security of processing', page: 51, text: PLACEHOLDER, sourceUrl: 'https://eur-lex.europa.eu/', version: 'Consolidated (to confirm)', effectiveDate: '2018-05-25', status: 'Verified' },
];
