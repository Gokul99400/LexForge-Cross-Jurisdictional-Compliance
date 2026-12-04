import { useCallback, useEffect, useState } from 'react';
import {
  ArrowUpDown,
  CheckCircle2,
  Eye,
  MailCheck,
  MailWarning,
  RefreshCw,
  Search,
  ShieldAlert,
  UserCheck,
  UserX,
} from 'lucide-react';
import { Button } from '@/components/common/Button';
import { Modal } from '@/components/common/Modal';
import { PageHeader } from '@/components/common/PageHeader';
import { StatCard } from '@/components/common/StatCard';
import { EmptyState, ErrorState, LoadingState } from '@/components/common/States';
import { Tabs } from '@/components/common/Tabs';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import {
  approveUserAccount,
  getAdminAuditLogs,
  getAdminEmailLogs,
  getAdminUserDetail,
  getAdminUsers,
  getPendingApprovals,
  reactivateUserAccount,
  rejectUserAccount,
  retryEmailDelivery,
  suspendUserAccount,
  updateAdminUserRole,
} from '@/services/adminService';
import { ApiError } from '@/services/apiClient';
import type {
  AccountStatus,
  AdminUserDetail,
  AuditLogRecord,
  AuthUser,
  EmailDeliveryLogRecord,
  UserRole,
  UserSummaryCounts,
} from '@/types';
import { cn } from '@/utils/cn';
import { formatAccountStatus, formatUserRole, getUserInitials } from '@/utils/user';

const tabs = ['Pending Approvals', 'All Users', 'Approval Audit History', 'Email Delivery Logs'] as const;
type TabName = (typeof tabs)[number];

const STATUS_STYLES: Record<AccountStatus, string> = {
  PENDING_APPROVAL: 'bg-amber-100 text-amber-800 border-amber-200',
  APPROVED: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  REJECTED: 'bg-red-100 text-red-800 border-red-200',
  SUSPENDED: 'bg-slate-200 text-slate-800 border-slate-300',
};

type ActionModalKind = 'approve' | 'reject' | 'suspend' | 'reactivate';
type SortField = 'created_at' | 'full_name' | 'email' | 'organisation' | 'account_status';

function formatDate(iso?: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function StatusBadgePill({ status }: { status: AccountStatus }) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold',
        STATUS_STYLES[status],
      )}
    >
      {formatAccountStatus(status)}
    </span>
  );
}

export default function AdminApprovals() {
  const { user: currentAdmin } = useAuth();
  const toast = useToast();

  const [activeTab, setActiveTab] = useState<TabName>('Pending Approvals');

  // Shared summary counts from backend
  const [summary, setSummary] = useState<UserSummaryCounts>({
    total_users: 0,
    pending_requests: 0,
    approved_accounts: 0,
    rejected_accounts: 0,
    suspended_accounts: 0,
  });

  // Pending Approvals tab state
  const [pendingSearch, setPendingSearch] = useState('');
  const [pendingSortBy, setPendingSortBy] = useState<SortField>('created_at');
  const [pendingSortDir, setPendingSortDir] = useState<'asc' | 'desc'>('asc');
  const [pendingPage, setPendingPage] = useState(1);
  const [pendingUsers, setPendingUsers] = useState<AuthUser[]>([]);
  const [pendingTotal, setPendingTotal] = useState(0);
  const [pendingLoading, setPendingLoading] = useState(true);
  const [pendingError, setPendingError] = useState<string | null>(null);

  // All Users tab state
  const [usersSearch, setUsersSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<AccountStatus | 'ALL'>('ALL');
  const [usersSortBy, setUsersSortBy] = useState<SortField>('created_at');
  const [usersSortDir, setUsersSortDir] = useState<'asc' | 'desc'>('desc');
  const [usersPage, setUsersPage] = useState(1);
  const [allUsers, setAllUsers] = useState<AuthUser[]>([]);
  const [allUsersTotal, setAllUsersTotal] = useState(0);
  const [usersLoading, setUsersLoading] = useState(false);
  const [usersError, setUsersError] = useState<string | null>(null);

  // Audit & Email logs state
  const [auditLogs, setAuditLogs] = useState<AuditLogRecord[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditError, setAuditError] = useState<string | null>(null);

  const [emailLogs, setEmailLogs] = useState<EmailDeliveryLogRecord[]>([]);
  const [emailLoading, setEmailLoading] = useState(false);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [retryingLogId, setRetryingLogId] = useState<string | null>(null);

  // Applicant details drawer
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailData, setDetailData] = useState<AdminUserDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  // Action modal
  const [actionTarget, setActionTarget] = useState<AuthUser | null>(null);
  const [actionKind, setActionKind] = useState<ActionModalKind | null>(null);
  const [actionReason, setActionReason] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);
  const [submittingAction, setSubmittingAction] = useState(false);

  const pageSize = 10;

  const loadPending = useCallback(async () => {
    setPendingLoading(true);
    setPendingError(null);
    try {
      const res = await getPendingApprovals({
        q: pendingSearch,
        sortBy: pendingSortBy,
        sortDir: pendingSortDir,
        page: pendingPage,
        pageSize,
      });
      setPendingUsers(res.items);
      setPendingTotal(res.total);
      setSummary(res.summary);
    } catch (err) {
      setPendingError(err instanceof ApiError ? err.message : 'Unable to load pending registration requests.');
    } finally {
      setPendingLoading(false);
    }
  }, [pendingSearch, pendingSortBy, pendingSortDir, pendingPage]);

  const loadAllUsers = useCallback(async () => {
    setUsersLoading(true);
    setUsersError(null);
    try {
      const res = await getAdminUsers({
        q: usersSearch,
        status: statusFilter,
        sortBy: usersSortBy,
        sortDir: usersSortDir,
        page: usersPage,
        pageSize,
      });
      setAllUsers(res.items);
      setAllUsersTotal(res.total);
      setSummary(res.summary);
    } catch (err) {
      setUsersError(err instanceof ApiError ? err.message : 'Unable to load user directory.');
    } finally {
      setUsersLoading(false);
    }
  }, [usersSearch, statusFilter, usersSortBy, usersSortDir, usersPage]);

  const loadAuditLogs = useCallback(async () => {
    setAuditLoading(true);
    setAuditError(null);
    try {
      setAuditLogs(await getAdminAuditLogs(100));
    } catch (err) {
      setAuditError(err instanceof ApiError ? err.message : 'Unable to load approval audit history.');
    } finally {
      setAuditLoading(false);
    }
  }, []);

  const loadEmailLogs = useCallback(async () => {
    setEmailLoading(true);
    setEmailError(null);
    try {
      setEmailLogs(await getAdminEmailLogs(100));
    } catch (err) {
      setEmailError(err instanceof ApiError ? err.message : 'Unable to load email delivery logs.');
    } finally {
      setEmailLoading(false);
    }
  }, []);

  const refreshCurrentTab = useCallback(async () => {
    if (activeTab === 'Pending Approvals') {
      await loadPending();
    } else if (activeTab === 'All Users') {
      await loadAllUsers();
    } else if (activeTab === 'Approval Audit History') {
      await loadAuditLogs();
    } else {
      await loadEmailLogs();
    }
  }, [activeTab, loadPending, loadAllUsers, loadAuditLogs, loadEmailLogs]);

  useEffect(() => {
    void refreshCurrentTab();
  }, [refreshCurrentTab]);

  const openDetails = async (target: AuthUser) => {
    setDetailOpen(true);
    setDetailLoading(true);
    setDetailData(null);
    try {
      const detail = await getAdminUserDetail(target.id);
      setDetailData(detail);
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Failed to load applicant details.', 'error');
      setDetailOpen(false);
    } finally {
      setDetailLoading(false);
    }
  };

  const openActionModal = (target: AuthUser, kind: ActionModalKind) => {
    setActionTarget(target);
    setActionKind(kind);
    setActionReason('');
    setActionError(null);
  };

  const closeActionModal = () => {
    setActionTarget(null);
    setActionKind(null);
    setActionReason('');
    setActionError(null);
  };

  const handleConfirmAction = async () => {
    if (!actionTarget || !actionKind) return;
    setActionError(null);

    if (actionKind === 'reject' && actionReason.trim().length < 3) {
      setActionError('Please enter a rejection reason (at least 3 characters).');
      return;
    }

    setSubmittingAction(true);
    try {
      let result;
      if (actionKind === 'approve') {
        result = await approveUserAccount(actionTarget.id, actionReason);
      } else if (actionKind === 'reject') {
        result = await rejectUserAccount(actionTarget.id, actionReason);
      } else if (actionKind === 'suspend') {
        result = await suspendUserAccount(actionTarget.id, actionReason);
      } else {
        result = await reactivateUserAccount(actionTarget.id, actionReason);
      }

      if (actionKind === 'suspend') {
        toast(result.message, 'success');
      } else if (result.email_notified) {
        toast(result.message, 'success');
      } else {
        toast(result.message, 'error');
      }

      closeActionModal();
      await Promise.all([
        loadPending(),
        activeTab === 'All Users' ? loadAllUsers() : Promise.resolve(),
      ]);
      if (detailOpen && detailData?.user.id === actionTarget.id) {
        setDetailData(await getAdminUserDetail(actionTarget.id));
      }
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : 'Action failed.';
      setActionError(msg);
      toast(msg, 'error');
    } finally {
      setSubmittingAction(false);
    }
  };

  const handleRoleChange = async (target: AuthUser, newRole: UserRole) => {
    try {
      const updated = await updateAdminUserRole(target.id, newRole);
      toast(`Updated ${updated.email} role to ${formatUserRole(updated.role)}.`);
      await refreshCurrentTab();
      if (detailOpen && detailData?.user.id === target.id) {
        setDetailData(await getAdminUserDetail(target.id));
      }
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not update role.', 'error');
    }
  };

  const handleRetryEmail = async (logId: string) => {
    setRetryingLogId(logId);
    try {
      const updated = await retryEmailDelivery(logId);
      setEmailLogs((prev) => prev.map((l) => (l.id === logId ? updated : l)));
      if (updated.delivery_status === 'SENT') {
        toast('Email notification delivered successfully.', 'success');
      } else {
        toast(updated.error_message || 'Email delivery retry failed.', 'error');
      }
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Retry request failed.', 'error');
    } finally {
      setRetryingLogId(null);
    }
  };

  const togglePendingSort = (col: SortField) => {
    if (pendingSortBy === col) {
      setPendingSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setPendingSortBy(col);
      setPendingSortDir('asc');
    }
    setPendingPage(1);
  };

  const toggleUsersSort = (col: SortField) => {
    if (usersSortBy === col) {
      setUsersSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setUsersSortBy(col);
      setUsersSortDir('asc');
    }
    setUsersPage(1);
  };

  const pendingTotalPages = Math.max(1, Math.ceil(pendingTotal / pageSize));
  const usersTotalPages = Math.max(1, Math.ceil(allUsersTotal / pageSize));

  return (
    <>
      <PageHeader
        title="User Access Management"
        description="Review registration requests and manage access to the LexForge regulatory intelligence platform."
        actions={
          <Button variant="secondary" onClick={() => void refreshCurrentTab()}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Refresh
          </Button>
        }
      />

      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <StatCard label="Total Users" value={summary.total_users} accent="brand" />
        <StatCard label="Pending Approvals" value={summary.pending_requests} accent="warn" />
        <StatCard label="Approved Users" value={summary.approved_accounts} accent="ok" />
        <StatCard label="Rejected Users" value={summary.rejected_accounts} accent="danger" />
        <StatCard label="Suspended Users" value={summary.suspended_accounts} accent="danger" />
      </div>

      <Tabs
        tabs={[...tabs]}
        active={activeTab}
        onChange={(t) => setActiveTab(t as TabName)}
      />

      {/* TAB 1: Pending Approvals */}
      {activeTab === 'Pending Approvals' && (
        <div className="card p-4 sm:p-5">
          <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="relative w-full sm:max-w-xs">
              <label htmlFor="pending-search" className="sr-only">Search by name or email</label>
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" aria-hidden />
              <input
                id="pending-search"
                className="input pl-9"
                placeholder="Search by name or email…"
                value={pendingSearch}
                onChange={(e) => {
                  setPendingSearch(e.target.value);
                  setPendingPage(1);
                }}
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => togglePendingSort('created_at')}
              >
                <ArrowUpDown className="h-3.5 w-3.5" aria-hidden />
                Sort by date ({pendingSortDir === 'asc' ? 'Oldest' : 'Newest'})
              </Button>
            </div>
          </div>

          {pendingLoading ? (
            <LoadingState label="Loading pending registration requests" />
          ) : pendingError ? (
            <ErrorState message={pendingError} onRetry={() => void loadPending()} />
          ) : pendingUsers.length === 0 ? (
            <EmptyState
              title="No pending registration requests."
              description="New registration submissions awaiting administrator review will appear here."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => togglePendingSort('full_name')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          Applicant <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => togglePendingSort('email')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          Email <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => togglePendingSort('organisation')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          Organisation <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4 font-semibold">Requested Role</th>
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => togglePendingSort('created_at')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          Registered Date <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4 font-semibold">Status</th>
                      <th className="py-2.5 text-right font-semibold">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {pendingUsers.map((u) => (
                      <tr key={u.id} className="transition-colors hover:bg-slate-50/70">
                        <td className="py-3 pr-4">
                          <div className="flex items-center gap-2.5">
                            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-sidebar text-xs font-semibold text-white" aria-hidden>
                              {getUserInitials(u.full_name)}
                            </span>
                            <span className="font-medium text-ink">{u.full_name}</span>
                          </div>
                        </td>
                        <td className="py-3 pr-4 text-ink">{u.email}</td>
                        <td className="py-3 pr-4 text-muted">{u.organisation}</td>
                        <td className="py-3 pr-4 text-xs font-medium text-ink">{formatUserRole(u.role)}</td>
                        <td className="py-3 pr-4 whitespace-nowrap text-xs text-muted">{formatDate(u.created_at)}</td>
                        <td className="py-3 pr-4"><StatusBadgePill status={u.account_status} /></td>
                        <td className="py-3 text-right">
                          <div className="inline-flex flex-wrap justify-end gap-1.5">
                            <Button size="sm" variant="secondary" disabled={submittingAction} onClick={() => void openDetails(u)}>
                              <Eye className="h-3.5 w-3.5" aria-hidden /> View Details
                            </Button>
                            <Button size="sm" disabled={submittingAction} onClick={() => openActionModal(u, 'approve')}>
                              <UserCheck className="h-3.5 w-3.5" aria-hidden /> Approve
                            </Button>
                            <Button size="sm" variant="danger" disabled={submittingAction} onClick={() => openActionModal(u, 'reject')}>
                              <UserX className="h-3.5 w-3.5" aria-hidden /> Reject
                            </Button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-xs text-muted">
                <span>
                  Page {pendingPage} of {pendingTotalPages} ({pendingTotal} pending)
                </span>
                <div className="flex gap-2">
                  <Button size="sm" variant="secondary" disabled={pendingPage <= 1} onClick={() => setPendingPage((p) => p - 1)}>
                    Previous
                  </Button>
                  <Button size="sm" variant="secondary" disabled={pendingPage >= pendingTotalPages} onClick={() => setPendingPage((p) => p + 1)}>
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 2: All Users */}
      {activeTab === 'All Users' && (
        <div className="card p-4 sm:p-5">
          <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="relative w-full sm:max-w-xs">
              <label htmlFor="all-users-search" className="sr-only">Search users</label>
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" aria-hidden />
              <input
                id="all-users-search"
                className="input pl-9"
                placeholder="Search by name, email, or organisation…"
                value={usersSearch}
                onChange={(e) => {
                  setUsersSearch(e.target.value);
                  setUsersPage(1);
                }}
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <label htmlFor="all-users-status-filter" className="sr-only">Filter by account status</label>
              <select
                id="all-users-status-filter"
                className="input w-auto"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value as AccountStatus | 'ALL');
                  setUsersPage(1);
                }}
              >
                <option value="ALL">All statuses</option>
                <option value="PENDING_APPROVAL">Pending approval</option>
                <option value="APPROVED">Approved</option>
                <option value="REJECTED">Rejected</option>
                <option value="SUSPENDED">Suspended</option>
              </select>
            </div>
          </div>

          {usersLoading ? (
            <LoadingState label="Loading all users" />
          ) : usersError ? (
            <ErrorState message={usersError} onRetry={() => void loadAllUsers()} />
          ) : allUsers.length === 0 ? (
            <EmptyState
              title="No matching users"
              description="Adjust your search query or status filter to view accounts."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => toggleUsersSort('full_name')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          User name <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => toggleUsersSort('email')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          Email <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => toggleUsersSort('organisation')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          Organisation <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4 font-semibold">Role</th>
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => toggleUsersSort('account_status')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          Account status <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4">
                        <button type="button" onClick={() => toggleUsersSort('created_at')} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                          Registration date <ArrowUpDown className="h-3 w-3" aria-hidden />
                        </button>
                      </th>
                      <th className="py-2.5 pr-4 font-semibold">Last login</th>
                      <th className="py-2.5 text-right font-semibold">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {allUsers.map((u) => {
                      const isSelf = currentAdmin?.id === u.id;
                      const isProtected = u.is_primary_admin || isSelf;
                      return (
                        <tr key={u.id} className="transition-colors hover:bg-slate-50/70">
                          <td className="py-3 pr-4">
                            <div className="flex items-center gap-2.5">
                              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal text-xs font-semibold text-white" aria-hidden>
                                {getUserInitials(u.full_name)}
                              </span>
                              <div>
                                <p className="font-medium text-ink">{u.full_name}</p>
                                {u.is_primary_admin && <p className="text-[11px] font-medium text-brand">Primary Admin</p>}
                              </div>
                            </div>
                          </td>
                          <td className="py-3 pr-4 text-ink">{u.email}</td>
                          <td className="py-3 pr-4 text-muted">{u.organisation}</td>
                          <td className="py-3 pr-4 text-xs font-medium text-ink">{formatUserRole(u.role)}</td>
                          <td className="py-3 pr-4"><StatusBadgePill status={u.account_status} /></td>
                          <td className="py-3 pr-4 whitespace-nowrap text-xs text-muted">{formatDate(u.created_at)}</td>
                          <td className="py-3 pr-4 whitespace-nowrap text-xs text-muted">{formatDate(u.last_login_at)}</td>
                          <td className="py-3 text-right">
                            <div className="inline-flex flex-wrap justify-end gap-1.5">
                              <Button size="sm" variant="secondary" disabled={submittingAction} onClick={() => void openDetails(u)}>
                                <Eye className="h-3.5 w-3.5" aria-hidden /> View Details
                              </Button>
                              {(u.account_status === 'PENDING_APPROVAL' || u.account_status === 'REJECTED') && u.email_verified && (
                                <Button size="sm" disabled={submittingAction} onClick={() => openActionModal(u, 'approve')}>
                                  <UserCheck className="h-3.5 w-3.5" aria-hidden /> Approve
                                </Button>
                              )}
                              {u.account_status === 'APPROVED' && !isProtected && (
                                <Button size="sm" variant="secondary" disabled={submittingAction} onClick={() => openActionModal(u, 'suspend')}>
                                  <ShieldAlert className="h-3.5 w-3.5" aria-hidden /> Suspend
                                </Button>
                              )}
                              {u.account_status === 'SUSPENDED' && (
                                <Button size="sm" disabled={submittingAction} onClick={() => openActionModal(u, 'reactivate')}>
                                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden /> Reactivate
                                </Button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-xs text-muted">
                <span>
                  Page {usersPage} of {usersTotalPages} ({allUsersTotal} total)
                </span>
                <div className="flex gap-2">
                  <Button size="sm" variant="secondary" disabled={usersPage <= 1} onClick={() => setUsersPage((p) => p - 1)}>
                    Previous
                  </Button>
                  <Button size="sm" variant="secondary" disabled={usersPage >= usersTotalPages} onClick={() => setUsersPage((p) => p + 1)}>
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 3: Approval Audit History */}
      {activeTab === 'Approval Audit History' && (
        <div className="card p-4 sm:p-5">
          {auditLoading ? (
            <LoadingState label="Loading approval audit history" />
          ) : auditError ? (
            <ErrorState message={auditError} onRetry={() => void loadAuditLogs()} />
          ) : auditLogs.length === 0 ? (
            <EmptyState title="No audit events recorded yet" description="Account registrations, approvals, rejections, and suspensions will appear here." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
                    <th className="py-2.5 pr-4 font-semibold">Administrator</th>
                    <th className="py-2.5 pr-4 font-semibold">Affected user</th>
                    <th className="py-2.5 pr-4 font-semibold">Action</th>
                    <th className="py-2.5 pr-4 font-semibold">Previous status</th>
                    <th className="py-2.5 pr-4 font-semibold">New status</th>
                    <th className="py-2.5 pr-4 font-semibold">Reason</th>
                    <th className="py-2.5 font-semibold">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {auditLogs.map((log) => (
                    <tr key={log.id} className="hover:bg-slate-50/70">
                      <td className="py-2.5 pr-4 text-xs text-ink">{log.actor_email ?? 'System'}</td>
                      <td className="py-2.5 pr-4">
                        <p className="text-sm font-medium text-ink">{log.user_name ?? 'User'}</p>
                        <p className="text-xs text-muted">{log.user_email ?? log.user_id}</p>
                      </td>
                      <td className="py-2.5 pr-4 font-mono text-xs font-semibold text-ink">{log.action}</td>
                      <td className="py-2.5 pr-4 text-xs text-muted">{log.previous_status ?? '—'}</td>
                      <td className="py-2.5 pr-4 text-xs font-semibold text-ink">{log.new_status}</td>
                      <td className="py-2.5 pr-4 text-xs text-muted">{log.reason ?? '—'}</td>
                      <td className="py-2.5 whitespace-nowrap text-xs text-muted">{formatDate(log.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* TAB 4: Email Delivery Logs */}
      {activeTab === 'Email Delivery Logs' && (
        <div className="card p-4 sm:p-5">
          {emailLoading ? (
            <LoadingState label="Loading email delivery logs" />
          ) : emailError ? (
            <ErrorState message={emailError} onRetry={() => void loadEmailLogs()} />
          ) : emailLogs.length === 0 ? (
            <EmptyState title="No email deliveries recorded yet" description="Notification attempts for registration requests, approvals, rejections, and resets are logged here." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
                    <th className="py-2.5 pr-4 font-semibold">Recipient</th>
                    <th className="py-2.5 pr-4 font-semibold">Email type</th>
                    <th className="py-2.5 pr-4 font-semibold">Delivery status</th>
                    <th className="py-2.5 pr-4 font-semibold">Provider message ID</th>
                    <th className="py-2.5 pr-4 font-semibold">Date</th>
                    <th className="py-2.5 pr-4 font-semibold">Error details</th>
                    <th className="py-2.5 text-right font-semibold">Retry</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {emailLogs.map((log) => (
                    <tr key={log.id} className="hover:bg-slate-50/70">
                      <td className="py-2.5 pr-4 text-ink">{log.recipient}</td>
                      <td className="py-2.5 pr-4 font-mono text-xs">{log.email_type}</td>
                      <td className="py-2.5 pr-4">
                        <span
                          className={cn(
                            'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold',
                            log.delivery_status === 'SENT' ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800',
                          )}
                        >
                          {log.delivery_status === 'SENT' ? (
                            <MailCheck className="h-3 w-3" aria-hidden />
                          ) : (
                            <MailWarning className="h-3 w-3" aria-hidden />
                          )}
                          {log.delivery_status}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4 font-mono text-xs text-muted">{log.provider_message_id ?? '—'}</td>
                      <td className="py-2.5 pr-4 whitespace-nowrap text-xs text-muted">{formatDate(log.created_at)}</td>
                      <td className="py-2.5 pr-4 text-xs text-danger">{log.error_message ?? '—'}</td>
                      <td className="py-2.5 text-right">
                        {log.delivery_status === 'FAILED' && (
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={retryingLogId === log.id}
                            onClick={() => void handleRetryEmail(log.id)}
                          >
                            {retryingLogId === log.id ? 'Retrying…' : `Retry (${log.retry_count})`}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Applicant Details Right-Side Drawer */}
      <Modal
        open={detailOpen}
        onOpenChange={setDetailOpen}
        side="right"
        wide
        title={detailData ? detailData.user.full_name : 'Applicant details'}
        description={detailData ? `${detailData.user.email} · ${detailData.user.organisation}` : 'Account inspection'}
        footer={
          detailData ? (
            <>
              {(detailData.user.account_status === 'PENDING_APPROVAL' || detailData.user.account_status === 'REJECTED') && detailData.user.email_verified && (
                <Button
                  disabled={submittingAction}
                  onClick={() => openActionModal(detailData.user, 'approve')}
                >
                  <UserCheck className="h-4 w-4" aria-hidden /> Approve Account
                </Button>
              )}
              {detailData.user.account_status === 'PENDING_APPROVAL' &&
                !detailData.user.is_primary_admin &&
                detailData.user.id !== currentAdmin?.id && (
                  <Button
                    variant="danger"
                    disabled={submittingAction}
                    onClick={() => openActionModal(detailData.user, 'reject')}
                  >
                    <UserX className="h-4 w-4" aria-hidden /> Reject Account
                  </Button>
                )}
              {detailData.user.account_status === 'APPROVED' &&
                !detailData.user.is_primary_admin &&
                detailData.user.id !== currentAdmin?.id && (
                  <Button
                    variant="secondary"
                    disabled={submittingAction}
                    onClick={() => openActionModal(detailData.user, 'suspend')}
                  >
                    <ShieldAlert className="h-4 w-4" aria-hidden /> Suspend Account
                  </Button>
                )}
              {detailData.user.account_status === 'SUSPENDED' && (
                <Button
                  disabled={submittingAction}
                  onClick={() => openActionModal(detailData.user, 'reactivate')}
                >
                  <CheckCircle2 className="h-4 w-4" aria-hidden /> Reactivate Account
                </Button>
              )}
            </>
          ) : undefined
        }
      >
        {detailLoading ? (
          <LoadingState label="Loading applicant details" />
        ) : detailData ? (
          <div className="space-y-6 text-sm">
            <div className="flex items-center gap-3">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-sidebar text-sm font-semibold text-white" aria-hidden>
                {getUserInitials(detailData.user.full_name)}
              </span>
              <div>
                <p className="text-base font-semibold text-ink">{detailData.user.full_name}</p>
                <p className="text-xs text-muted">{detailData.user.email}</p>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 rounded-lg border border-line bg-canvas p-4 sm:grid-cols-2">
              <div>
                <p className="meta">Full name</p>
                <p className="mt-0.5 font-medium">{detailData.user.full_name}</p>
              </div>
              <div>
                <p className="meta">Email</p>
                <p className="mt-0.5 font-medium">{detailData.user.email}</p>
              </div>
              <div>
                <p className="meta">Organisation</p>
                <p className="mt-0.5 font-medium">{detailData.user.organisation}</p>
              </div>
              <div>
                <p className="meta">Registration date</p>
                <p className="mt-0.5 text-xs">{formatDate(detailData.user.created_at)}</p>
              </div>
              <div>
                <p className="meta">Requested access role</p>
                {detailData.user.is_primary_admin || detailData.user.id === currentAdmin?.id ? (
                  <p className="mt-1 font-medium">{formatUserRole(detailData.user.role)}</p>
                ) : (
                  <select
                    aria-label="User role"
                    className="input mt-1 py-1 text-xs"
                    value={detailData.user.role}
                    onChange={(e) => void handleRoleChange(detailData.user, e.target.value as UserRole)}
                  >
                    <option value="ANALYST">Analyst</option>
                    <option value="LEGAL_REVIEWER">Legal Reviewer</option>
                    <option value="ADMIN">Admin</option>
                  </select>
                )}
              </div>
              <div>
                <p className="meta">Current account status</p>
                <p className="mt-1"><StatusBadgePill status={detailData.user.account_status} /></p>
              </div>
              <div>
                <p className="meta">Email verification status</p>
                <p className="mt-1">
                  <span
                    className={cn(
                      'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold',
                      detailData.user.email_verified
                        ? 'border-emerald-200 bg-emerald-100 text-emerald-800'
                        : 'border-amber-200 bg-amber-100 text-amber-800',
                    )}
                  >
                    {detailData.user.email_verified ? 'Verified' : 'Unverified'}
                  </span>
                </p>
                {detailData.email_logs.length > 0 && (
                  <p className="mt-1 text-[11px] text-muted">
                    {detailData.email_logs[0].email_type}: {detailData.email_logs[0].delivery_status}
                  </p>
                )}
              </div>
              <div>
                <p className="meta">Last login</p>
                <p className="mt-0.5 text-xs">{formatDate(detailData.user.last_login_at)}</p>
              </div>
            </div>

            <div className="rounded-lg border border-line p-4 text-xs space-y-1.5">
              <p className="font-semibold text-ink">Registration details</p>
              <p className="text-muted">User ID: <span className="font-mono text-ink">{detailData.user.id}</span></p>
              <p className="text-muted">Approved at: <span className="text-ink">{formatDate(detailData.user.approved_at)}</span></p>
              <p className="text-muted">Rejected at: <span className="text-ink">{formatDate(detailData.user.rejected_at)}</span></p>
            </div>

            {detailData.user.rejection_reason && (
              <div className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-900">
                <p className="font-semibold">Rejection reason</p>
                <p className="mt-1">{detailData.user.rejection_reason}</p>
              </div>
            )}

            <div>
              <h3 className="h-section mb-2">Audit history</h3>
              {detailData.audit_logs.length === 0 ? (
                <p className="text-xs text-muted">No audit entries yet.</p>
              ) : (
                <ul className="space-y-2">
                  {detailData.audit_logs.map((log) => (
                    <li key={log.id} className="rounded border border-line p-2.5 text-xs">
                      <div className="flex justify-between gap-2">
                        <span className="font-mono font-semibold">{log.action}</span>
                        <span className="text-muted">{formatDate(log.created_at)}</span>
                      </div>
                      <p className="mt-1 text-muted">
                        {log.previous_status ?? 'NONE'} → {log.new_status}
                        {log.actor_email ? ` · by ${log.actor_email}` : ''}
                      </p>
                      {log.reason && <p className="mt-1 text-ink">{log.reason}</p>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ) : null}
      </Modal>

      {/* Approve / Reject / Suspend / Reactivate Confirmation Modal */}
      <Modal
        open={Boolean(actionTarget && actionKind)}
        onOpenChange={(open) => {
          if (!open) closeActionModal();
        }}
        title={
          actionKind === 'approve'
            ? 'Approve this account?'
            : actionKind === 'reject'
              ? 'Reject registration request'
              : actionKind === 'suspend'
                ? 'Suspend user account?'
                : 'Reactivate user account?'
        }
        description={actionTarget ? `${actionTarget.full_name} (${actionTarget.email})` : undefined}
        footer={
          <>
            <Button variant="secondary" onClick={closeActionModal} disabled={submittingAction}>
              Cancel
            </Button>
            <Button
              variant={actionKind === 'reject' || actionKind === 'suspend' ? 'danger' : 'primary'}
              onClick={() => void handleConfirmAction()}
              disabled={submittingAction}
            >
              {submittingAction
                ? 'Processing…'
                : actionKind === 'approve'
                  ? 'Confirm Approval'
                  : actionKind === 'reject'
                    ? 'Confirm Rejection'
                    : actionKind === 'suspend'
                      ? 'Confirm Suspension'
                      : 'Confirm Reactivation'}
            </Button>
          </>
        }
      >
        <div className="space-y-3 text-sm">
          {actionKind === 'approve' && (
            <p className="text-muted">
              Once approved, the user will be able to sign in to LexForge.
            </p>
          )}
          {actionKind === 'reject' && (
            <p className="text-muted">
              Rejecting <strong>{actionTarget?.full_name}</strong> denies workspace access and emails the rejection reason to the applicant.
            </p>
          )}
          {actionKind === 'suspend' && (
            <p className="text-muted">
              Suspending <strong>{actionTarget?.full_name}</strong> immediately revokes all active refresh sessions and blocks access.
            </p>
          )}
          {actionKind === 'reactivate' && (
            <p className="text-muted">
              Reactivating <strong>{actionTarget?.full_name}</strong> restores approved sign-in access and sends a notification email.
            </p>
          )}

          <div>
            <label htmlFor="action-reason" className="label">
              {actionKind === 'reject' ? 'Rejection reason (required)' : 'Audit note (optional)'}
            </label>
            <textarea
              id="action-reason"
              rows={3}
              className="input"
              placeholder={
                actionKind === 'reject'
                  ? 'Enter the reason for rejecting this registration request.'
                  : 'Optional note for the approval audit log…'
              }
              value={actionReason}
              onChange={(e) => {
                setActionReason(e.target.value);
                if (actionError) setActionError(null);
              }}
            />
          </div>

          {actionError && (
            <p className="text-xs font-medium text-danger" role="alert">
              {actionError}
            </p>
          )}
        </div>
      </Modal>
    </>
  );
}
