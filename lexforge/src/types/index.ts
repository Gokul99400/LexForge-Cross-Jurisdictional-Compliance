export type JurisdictionName = 'India' | 'European Union' | 'Germany';
export type VerificationStatus = 'Verified' | 'Needs Review' | 'Pending' | 'Rejected';
export type Classification = 'Direct Conflict' | 'Potential Conflict' | 'Regulatory Tension' | 'No Conflict';
export type ReviewStatus = 'Potential Issue' | 'Needs Review' | 'Unresolved' | 'Reviewed';
export type ImplStatus = 'Planned' | 'In Progress' | 'Implemented' | 'Needs Review';

export interface LegalDocument {
  id: string; name: string; jurisdiction: 'India' | 'European Union'; type: string; version: string;
  effectiveDate: string; publicationDate: string; status: VerificationStatus; provisions: number; sourceUrl: string; note: string;
}
export interface Provision {
  id: string; docId: string; reference: string; page: number; text: string; sourceUrl: string;
  version: string; effectiveDate: string; status: VerificationStatus;
}
export type ValidationState = 'Verified' | 'Pending' | 'Rejected' | 'Not started';
export interface Evidence {
  id: string; jurisdiction: 'India' | 'European Union'; document: string; reference: string; claim: string;
  quotation: string; version: string; sourceUrl: string; page: number; obligation: string; conflictId: string;
  quotationCheck: ValidationState; sourceCheck: ValidationState; interpretationReview: ValidationState;
  history: { date: string; actor: string; event: string }[];
}
export interface Conflict {
  id: string; issue: string; jurisdictionA: string; jurisdictionB: string; classification: Classification; reviewStatus: ReviewStatus;
  provisions: string[]; evidenceIds: string[]; obligationA: string; obligationB: string; interaction: string;
  conditions: string; missingFacts: string[]; reasoning: string; resolution: string; engineeringImpact: string[]; humanReview: string;
}
export type NodeKind = 'application' | 'api' | 'database' | 'security' | 'compliance' | 'external';
export interface ArchComponent {
  id: string; label: string; kind: NodeKind; x: number; y: number; purpose: string; requirements: string[];
  obligations: string[]; evidenceIds: string[]; jurisdictions: string[]; status: ImplStatus; tests: string[];
}
export interface ArchEdge { id: string; source: string; target: string; label?: string }
export interface Policy {
  id: string; name: string; jurisdictions: string[]; status: 'Draft' | 'In Review' | 'Approved'; updated: string;
  evidenceIds: string[]; reviewStatus: ReviewStatus; sections: Record<string, string>;
}
export interface Amendment {
  documentId: string; provision: string; title: string; existingRule: string; proposedChange: string; effectiveDate: string;
}
export type ChangeKind = 'Added' | 'Modified' | 'Unchanged' | 'Requires review';
export interface ImpactItem { area: string; item: string; before: string; after: string; change: ChangeKind }
export interface ImpactReport {
  title: string; affectedObligations: string[]; affectedPolicies: string[]; affectedComponents: string[];
  requirementChanges: string[]; testsToRerun: string[]; humanReview: string[]; comparison: ImpactItem[];
}
export interface AnalysisRecord { id: string; feature: string; jurisdiction: string; date: string; status: 'Completed' | 'In Progress' | 'Needs Review' | 'Draft' }
export interface ActivityEvent { id: string; icon: 'upload' | 'check' | 'analysis' | 'amend'; text: string; time: string }
export interface ReportRecord { id: string; title: string; feature: string; jurisdiction: string; date: string; status: 'Final Draft' | 'In Review' | 'Draft'; pages: number }
export type UserRole = 'ADMIN' | 'ANALYST' | 'LEGAL_REVIEWER';
export type AccountStatus = 'PENDING_APPROVAL' | 'APPROVED' | 'REJECTED' | 'SUSPENDED';

export interface AuthUser {
  id: string;
  full_name: string;
  email: string;
  organisation: string;
  role: UserRole;
  account_status: AccountStatus;
  email_verified: boolean;
  email_verified_at?: string | null;
  is_primary_admin: boolean;
  created_at: string;
  updated_at: string;
  approved_at?: string | null;
  rejected_at?: string | null;
  rejection_reason?: string | null;
  last_login_at?: string | null;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  organisation: string;
  password: string;
}

export interface RegisterResult {
  user: AuthUser;
  verification_email_sent: boolean;
  admin_notified: boolean;
  message: string;
}

export interface VerifyEmailPayload {
  email: string;
  otp: string;
}

export interface VerifyEmailResult {
  user: AuthUser;
  admin_notified: boolean;
  message: string;
}

export interface ResendOtpResult {
  email_sent: boolean;
  cooldown_seconds: number;
  message: string;
}

export interface EmailVerificationStatus {
  email_verified: boolean;
  can_resend: boolean;
  cooldown_seconds: number;
  expires_in_seconds: number;
}

export interface LoginPayload {
  email: string;
  password: string;
  remember_me: boolean;
}

export interface UserSummaryCounts {
  total_users: number;
  pending_requests: number;
  approved_accounts: number;
  rejected_accounts: number;
  suspended_accounts: number;
}

export interface PaginatedUsersResponse {
  items: AuthUser[];
  total: number;
  page: number;
  page_size: number;
  summary: UserSummaryCounts;
}

export interface AuditLogRecord {
  id: string;
  user_id: string;
  user_email?: string | null;
  user_name?: string | null;
  action: string;
  performed_by?: string | null;
  actor_email?: string | null;
  previous_status?: string | null;
  new_status: string;
  reason?: string | null;
  created_at: string;
}

export interface EmailDeliveryLogRecord {
  id: string;
  recipient: string;
  email_type: string;
  delivery_status: string;
  provider_message_id?: string | null;
  error_message?: string | null;
  related_user_id?: string | null;
  retry_count: number;
  created_at: string;
}

export interface AdminUserDetail {
  user: AuthUser;
  audit_logs: AuditLogRecord[];
  email_logs: EmailDeliveryLogRecord[];
}

export interface AdminActionResult {
  user: AuthUser;
  email_notified: boolean;
  message: string;
}

export interface FeatureInput {
  productName: string; featureName: string; description: string; jurisdictions: string[]; dataCategories: string[];
  origin: string; destination: string; purpose: string; controller: string; processor: string; userRoles: string[];
  storageLocation: string; recipients: string[]; retention: string; specialCategory: boolean;
}
