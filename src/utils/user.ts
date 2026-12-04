import type { AccountStatus, UserRole } from '@/types';

export function getUserInitials(fullName?: string | null): string {
  if (!fullName) return 'LF';
  const parts = fullName.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'LF';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function formatUserRole(role?: UserRole | string | null): string {
  switch (role) {
    case 'ADMIN':
      return 'Admin';
    case 'LEGAL_REVIEWER':
      return 'Legal Reviewer';
    case 'ANALYST':
      return 'Analyst';
    default:
      return role ?? 'Analyst';
  }
}

export function formatAccountStatus(status: AccountStatus | string): string {
  switch (status) {
    case 'PENDING_APPROVAL':
      return 'Pending Approval';
    case 'APPROVED':
      return 'Approved';
    case 'REJECTED':
      return 'Rejected';
    case 'SUSPENDED':
      return 'Suspended';
    default:
      return status;
  }
}
