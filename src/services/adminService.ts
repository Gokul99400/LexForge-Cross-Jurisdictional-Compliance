import type {
  AccountStatus,
  AdminActionResult,
  AdminUserDetail,
  AuditLogRecord,
  AuthUser,
  EmailDeliveryLogRecord,
  PaginatedUsersResponse,
  UserRole,
} from '@/types';
import { requestJson } from './apiClient';

export interface ListUsersParams {
  q?: string;
  status?: AccountStatus | 'ALL';
  role?: UserRole | 'ALL';
  sortBy?: 'created_at' | 'full_name' | 'email' | 'organisation' | 'account_status' | 'role';
  sortDir?: 'asc' | 'desc';
  page?: number;
  pageSize?: number;
}

export async function getAdminUsers(params: ListUsersParams = {}): Promise<PaginatedUsersResponse> {
  const search = new URLSearchParams();
  if (params.q?.trim()) search.set('q', params.q.trim());
  if (params.status && params.status !== 'ALL') search.set('status', params.status);
  if (params.role && params.role !== 'ALL') search.set('role', params.role);
  if (params.sortBy) search.set('sort_by', params.sortBy);
  if (params.sortDir) search.set('sort_dir', params.sortDir);
  if (params.page) search.set('page', String(params.page));
  if (params.pageSize) search.set('page_size', String(params.pageSize));
  const qs = search.toString();
  return requestJson<PaginatedUsersResponse>(`/api/admin/users${qs ? `?${qs}` : ''}`);
}

export async function getPendingApprovals(params: Omit<ListUsersParams, 'status' | 'role'> = {}): Promise<PaginatedUsersResponse> {
  const search = new URLSearchParams();
  if (params.q?.trim()) search.set('q', params.q.trim());
  if (params.sortBy) search.set('sort_by', params.sortBy);
  if (params.sortDir) search.set('sort_dir', params.sortDir);
  if (params.page) search.set('page', String(params.page));
  if (params.pageSize) search.set('page_size', String(params.pageSize));
  const qs = search.toString();
  return requestJson<PaginatedUsersResponse>(`/api/admin/approvals/pending${qs ? `?${qs}` : ''}`);
}

export async function getAdminUserDetail(userId: string): Promise<AdminUserDetail> {
  return requestJson<AdminUserDetail>(`/api/admin/users/${userId}`);
}

export async function approveUserAccount(userId: string, reason?: string): Promise<AdminActionResult> {
  return requestJson<AdminActionResult>(`/api/admin/users/${userId}/approve`, {
    method: 'POST',
    body: JSON.stringify({ reason: reason?.trim() || null }),
  });
}

export async function rejectUserAccount(userId: string, reason: string): Promise<AdminActionResult> {
  return requestJson<AdminActionResult>(`/api/admin/users/${userId}/reject`, {
    method: 'POST',
    body: JSON.stringify({ reason: reason.trim() }),
  });
}

export async function suspendUserAccount(userId: string, reason?: string): Promise<AdminActionResult> {
  return requestJson<AdminActionResult>(`/api/admin/users/${userId}/suspend`, {
    method: 'POST',
    body: JSON.stringify({ reason: reason?.trim() || null }),
  });
}

export async function reactivateUserAccount(userId: string, reason?: string): Promise<AdminActionResult> {
  return requestJson<AdminActionResult>(`/api/admin/users/${userId}/reactivate`, {
    method: 'POST',
    body: JSON.stringify({ reason: reason?.trim() || null }),
  });
}

export async function updateAdminUserRole(userId: string, role: UserRole): Promise<AuthUser> {
  return requestJson<AuthUser>(`/api/admin/users/${userId}/role`, {
    method: 'PATCH',
    body: JSON.stringify({ role }),
  });
}

export async function getAdminAuditLogs(limit = 100): Promise<AuditLogRecord[]> {
  return requestJson<AuditLogRecord[]>(`/api/admin/audit-logs?limit=${limit}`);
}

export async function getAdminEmailLogs(limit = 100): Promise<EmailDeliveryLogRecord[]> {
  return requestJson<EmailDeliveryLogRecord[]>(`/api/admin/email-logs?limit=${limit}`);
}

export async function retryEmailDelivery(logId: string): Promise<EmailDeliveryLogRecord> {
  return requestJson<EmailDeliveryLogRecord>(`/api/admin/email-logs/${logId}/retry`, {
    method: 'POST',
  });
}
