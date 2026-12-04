import type { ActivityEvent, AnalysisRecord } from '@/types';

export const stats = [
  { label: 'Legal Documents', value: '12', hint: 'Across 2 jurisdictions' },
  { label: 'Verified Provisions', value: '186', hint: 'Quotation and source checked' },
  { label: 'Analysis Runs', value: '08', hint: 'Demo runs this quarter' },
  { label: 'Potential Issues', value: '05', hint: 'Awaiting review' },
  { label: 'Verified Evidence', value: '42', hint: 'Quotation verified only' },
  { label: 'Pending Reviews', value: '03', hint: 'Legal interpretation' },
];
export const issuesByJurisdiction = [
  { name: 'India', issues: 3 }, { name: 'European Union', issues: 4 }, { name: 'Germany', issues: 1 },
];
export const activityOverTime = [
  { month: 'Jun', runs: 1 }, { month: 'Jul', runs: 2 }, { month: 'Aug', runs: 1 }, { month: 'Sep', runs: 3 }, { month: 'Oct', runs: 4 }, { month: 'Nov', runs: 8 },
];
export const classificationDistribution = [
  { name: 'Direct Conflict', value: 1, color: '#DC2626' }, { name: 'Potential Conflict', value: 2, color: '#D97706' },
  { name: 'Regulatory Tension', value: 1, color: '#2563EB' }, { name: 'No Conflict', value: 1, color: '#16A34A' },
];
export const corpusCoverage = [
  { name: 'Data protection', coverage: 85 }, { name: 'Health data', coverage: 60 }, { name: 'Transfers', coverage: 75 }, { name: 'Security', coverage: 70 }, { name: 'Breach', coverage: 40 },
];
export const recentAnalyses: AnalysisRecord[] = [
  { id: 'AN-2026-008', feature: 'International Doctor Access', jurisdiction: 'India, European Union', date: '2026-11-30', status: 'Completed' },
  { id: 'AN-2026-007', feature: 'Patient Record Sharing', jurisdiction: 'India, European Union', date: '2026-11-26', status: 'Needs Review' },
  { id: 'AN-2026-006', feature: 'Medical Data Retention', jurisdiction: 'India, European Union', date: '2026-11-22', status: 'In Progress' },
  { id: 'AN-2026-005', feature: 'Patient Data Deletion', jurisdiction: 'India', date: '2026-11-18', status: 'Draft' },
];
export const activity: ActivityEvent[] = [
  { id: 'a1', icon: 'analysis', text: 'Analysis AN-2026-008 completed (demo)', time: '2 hours ago' },
  { id: 'a2', icon: 'check', text: 'Evidence EV-003 interpretation reviewed', time: 'Yesterday' },
  { id: 'a3', icon: 'upload', text: 'Legal document DOC-002 uploaded', time: '2 days ago' },
  { id: 'a4', icon: 'amend', text: 'Amendment simulation created (not real law)', time: '3 days ago' },
];
