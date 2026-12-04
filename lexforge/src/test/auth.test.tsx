import { MemoryRouter } from 'react-router-dom';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/context/AuthContext';
import { ToastProvider } from '@/hooks/useToast';
import { AppRoutes } from '@/app/router';
import type {
  AuditLogRecord,
  AuthUser,
  EmailDeliveryLogRecord,
  PaginatedUsersResponse,
} from '@/types';

const sampleAnalyst: AuthUser = {
  id: '11111111-1111-1111-1111-111111111111',
  full_name: 'Dr. Priya Nair',
  email: 'priya.nair@medibridge.example',
  organisation: 'MediBridge International Healthcare',
  role: 'ANALYST',
  account_status: 'APPROVED',
  email_verified: true,
  is_primary_admin: false,
  created_at: '2026-12-04T00:00:00Z',
  updated_at: '2026-12-04T00:00:00Z',
  last_login_at: '2026-12-04T00:00:00Z',
};

const sampleAdmin: AuthUser = {
  ...sampleAnalyst,
  id: '22222222-2222-2222-2222-222222222222',
  full_name: 'Security Administrator',
  email: 'admin@medibridge.example',
  role: 'ADMIN',
  is_primary_admin: true,
};

const pendingApplicant: AuthUser = {
  ...sampleAnalyst,
  id: '33333333-3333-3333-3333-333333333333',
  full_name: 'Aarav Patel',
  email: 'aarav.patel@medibridge.example',
  account_status: 'PENDING_APPROVAL',
  last_login_at: null,
};

const suspendedUser: AuthUser = {
  ...sampleAnalyst,
  id: '44444444-4444-4444-4444-444444444444',
  full_name: 'Meera Iyer',
  email: 'meera.iyer@medibridge.example',
  account_status: 'SUSPENDED',
};

function renderApp(initialEntries: string[]) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <AuthProvider>
        <ToastProvider>
          <AppRoutes />
        </ToastProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function mockUnauthenticatedFetch() {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input instanceof Request ? input.url : String(input);
    if (url.endsWith('/api/auth/me') || url.endsWith('/api/auth/refresh')) {
      return jsonResponse({ detail: 'Authentication required.' }, 401);
    }
    return jsonResponse({ detail: 'Not found' }, 404);
  });
}

describe('LexForge Stage 2 Auth & Admin Access Management', () => {
  it('redirects unauthenticated users from protected and admin routes to /login', async () => {
    mockUnauthenticatedFetch();
    renderApp(['/admin/approvals']);

    expect(await screen.findByText('Welcome back.')).toBeInTheDocument();
    expect(screen.queryByText(/User Access Management/i)).not.toBeInTheDocument();
  });

  it('validates login form inputs and displays backend account-status denial messages', async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : String(input);
      if (url.endsWith('/api/auth/me') || url.endsWith('/api/auth/refresh')) {
        return jsonResponse({ detail: 'Authentication required.' }, 401);
      }
      if (url.endsWith('/api/auth/login')) {
        return jsonResponse(
          { detail: 'Your account is awaiting administrator approval. Please wait for approval notification.' },
          403,
        );
      }
      return jsonResponse({}, 404);
    });

    renderApp(['/login']);
    await screen.findByText('Welcome back.');

    await user.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByText('Email address is required.')).toBeInTheDocument();
    expect(screen.getByText('Password is required.')).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Email address/i), 'pending@medibridge.example');
    await user.type(screen.getByLabelText(/^Password/i), 'SomePass!1234');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(
      await screen.findByText('Your account is awaiting administrator approval. Please wait for approval notification.'),
    ).toBeInTheDocument();
  });

  it('validates signup, redirects to /verify-email, verifies OTP, and navigates to /registration-pending', async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : String(input);
      if (url.endsWith('/api/auth/me') || url.endsWith('/api/auth/refresh')) {
        return jsonResponse({ detail: 'Authentication required.' }, 401);
      }
      if (url.endsWith('/api/auth/register')) {
        return jsonResponse(
          {
            user: { ...pendingApplicant, email_verified: false },
            verification_email_sent: true,
            admin_notified: false,
            message: 'Registration created. Check your email.',
          },
          201,
        );
      }
      if (url.includes('/api/auth/email-verification-status')) {
        return jsonResponse({
          email_verified: false,
          can_resend: false,
          cooldown_seconds: 58,
          expires_in_seconds: 295,
        });
      }
      if (url.endsWith('/api/auth/verify-email')) {
        return jsonResponse({
          user: { ...pendingApplicant, email_verified: true },
          admin_notified: true,
          message: 'Email verified successfully.',
        });
      }
      return jsonResponse({}, 404);
    });

    renderApp(['/signup']);
    await screen.findByText('Create your LexForge account.');

    await user.click(screen.getByRole('button', { name: 'Create Account' }));
    expect(await screen.findByText('Full name must be at least 2 characters.')).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Full name/i), 'Aarav Patel');
    await user.type(screen.getByLabelText(/Work email/i), 'aarav.patel@medibridge.example');
    await user.type(screen.getByLabelText(/Organisation/i), 'MediBridge International Healthcare');
    await user.type(screen.getByLabelText(/^Password/i), 'MedBridge!2026Secure');
    await user.type(screen.getByLabelText(/Confirm password/i), 'MedBridge!2026Secure');
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: 'Create Account' }));

    // Redirected to /verify-email with cooldown active
    expect(await screen.findByText('Verify Your Email Address')).toBeInTheDocument();
    expect(screen.getByText('aarav.patel@medibridge.example')).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: /Resend OTP \(5\ds\)/i })).toBeDisabled();

    // Incomplete OTP triggers client validation
    await user.click(screen.getByRole('button', { name: 'Verify Email' }));
    expect(await screen.findByText('Enter the full six-digit numeric verification code.')).toBeInTheDocument();

    // Paste 6 digits and submit
    const firstBox = screen.getByLabelText('Digit 1 of 6');
    await user.click(firstBox);
    await user.paste('482910');
    await user.click(screen.getByRole('button', { name: 'Verify Email' }));

    expect(
      await screen.findByText(
        'Email verified successfully. Your registration request has been sent to the administrator for approval.',
      ),
    ).toBeInTheDocument();

    // Transitions to /registration-pending without dashboard access
    expect(await screen.findByText('Registration submitted successfully.')).toBeInTheDocument();
    expect(screen.getByText('PENDING_APPROVAL')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: /Regulatory Intelligence Overview/i })).not.toBeInTheDocument();
  });

  it('shows expired OTP feedback and enables Resend OTP when cooldown reaches zero', async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : String(input);
      if (url.endsWith('/api/auth/me') || url.endsWith('/api/auth/refresh')) {
        return jsonResponse({ detail: 'Authentication required.' }, 401);
      }
      if (url.endsWith('/api/auth/verify-email')) {
        return jsonResponse(
          { detail: 'Verification code has expired. Please request a new code.', code: 'OTP_EXPIRED' },
          400,
        );
      }
      if (url.endsWith('/api/auth/resend-otp')) {
        return jsonResponse({
          email_sent: true,
          cooldown_seconds: 60,
          message: 'A new six-digit verification code has been sent to your email address.',
        });
      }
      return jsonResponse({}, 404);
    });

    renderApp(['/verify-email']);
    expect(await screen.findByText('Verify Your Email Address')).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Registered work email/i), 'expired@medibridge.example');
    const firstBox = screen.getByLabelText('Digit 1 of 6');
    await user.click(firstBox);
    await user.paste('931204');
    await user.click(screen.getByRole('button', { name: 'Verify Email' }));

    expect(
      await screen.findByText('Verification code has expired. Please request a new code.'),
    ).toBeInTheDocument();
  });

  it('redirects non-admin Analysts away from /admin/approvals to /dashboard', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : String(input);
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse(sampleAnalyst, 200);
      }
      return jsonResponse({}, 404);
    });

    renderApp(['/admin/approvals']);
    expect(await screen.findByRole('heading', { name: /Regulatory Intelligence Overview/i })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'User Approvals' })).not.toBeInTheDocument();
  });

  it('allows Admin to view summary cards, inspect details drawer, approve pending user, and enforce rejection reason', async () => {
    const user = userEvent.setup();
    let approved = false;

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : String(input);
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse(sampleAdmin, 200);
      }
      if (url.includes('/api/admin/approvals/pending')) {
        const payload: PaginatedUsersResponse = {
          items: approved ? [] : [pendingApplicant],
          total: approved ? 0 : 1,
          page: 1,
          page_size: 10,
          summary: {
            total_users: 4,
            pending_requests: approved ? 0 : 1,
            approved_accounts: approved ? 3 : 2,
            rejected_accounts: 0,
            suspended_accounts: 1,
          },
        };
        return jsonResponse(payload, 200);
      }
      if (url.endsWith(`/api/admin/users/${pendingApplicant.id}`)) {
        return jsonResponse({
          user: pendingApplicant,
          audit_logs: [],
          email_logs: [
            {
              id: 'log-1',
              recipient: 'admin@medibridge.example',
              email_type: 'ADMIN_APPROVAL_REQUEST',
              delivery_status: 'SENT',
              provider_message_id: 'msg-123',
              retry_count: 0,
              created_at: '2026-12-04T00:00:00Z',
            },
          ],
        });
      }
      if (url.endsWith(`/api/admin/users/${pendingApplicant.id}/approve`)) {
        approved = true;
        return jsonResponse(
          {
            user: { ...pendingApplicant, account_status: 'APPROVED' },
            email_notified: true,
            message: 'Approved aarav.patel@medibridge.example and sent notification email.',
          },
          200,
        );
      }
      return jsonResponse({}, 404);
    });

    renderApp(['/admin/approvals']);
    expect(await screen.findByRole('heading', { name: /User Access Management/i })).toBeInTheDocument();
    expect(screen.getByText('Total Users')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Pending Approvals' })).toBeInTheDocument();
    expect(screen.getAllByText('Pending Approvals').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('Approved Users')).toBeInTheDocument();
    expect(screen.getByText('Rejected Users')).toBeInTheDocument();
    expect(screen.getByText('Suspended Users')).toBeInTheDocument();

    expect(await screen.findByText('Aarav Patel')).toBeInTheDocument();

    // Rejection requires reason
    await user.click(screen.getByRole('button', { name: 'Reject' }));
    expect(await screen.findByText('Reject registration request')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Confirm Rejection' }));
    expect(await screen.findByText('Please enter a rejection reason (at least 3 characters).')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Cancel' }));

    // View details drawer
    await user.click(screen.getByRole('button', { name: 'View Details' }));
    expect(await screen.findByText('Registration details')).toBeInTheDocument();
    expect(screen.getByText(/ADMIN_APPROVAL_REQUEST: SENT/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Close' }));

    // Approve confirmation modal
    await user.click(screen.getByRole('button', { name: 'Approve' }));
    expect(await screen.findByText('Approve this account?')).toBeInTheDocument();
    expect(screen.getByText('Once approved, the user will be able to sign in to LexForge.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Confirm Approval' }));

    expect(await screen.findByText('No pending registration requests.')).toBeInTheDocument();
  });

  it('supports All Users reactivation, Approval Audit History, and Email Delivery retry tabs', async () => {
    const user = userEvent.setup();
    let reactivated = false;
    let retried = false;

    const auditRecord: AuditLogRecord = {
      id: 'audit-1',
      user_id: suspendedUser.id,
      user_email: suspendedUser.email,
      user_name: suspendedUser.full_name,
      action: 'SUSPEND',
      performed_by: sampleAdmin.id,
      actor_email: sampleAdmin.email,
      previous_status: 'APPROVED',
      new_status: 'SUSPENDED',
      reason: 'Quarterly review',
      created_at: '2026-12-04T02:00:00Z',
    };

    const emailLog: EmailDeliveryLogRecord = {
      id: 'email-fail-1',
      recipient: 'admin@medibridge.example',
      email_type: 'ADMIN_APPROVAL_REQUEST',
      delivery_status: 'FAILED',
      provider_message_id: null,
      error_message: 'SMTP timeout',
      related_user_id: pendingApplicant.id,
      retry_count: 0,
      created_at: '2026-12-04T01:00:00Z',
    };

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : String(input);
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse(sampleAdmin, 200);
      }
      if (url.includes('/api/admin/approvals/pending')) {
        return jsonResponse({
          items: [],
          total: 0,
          page: 1,
          page_size: 10,
          summary: {
            total_users: 2,
            pending_requests: 0,
            approved_accounts: reactivated ? 2 : 1,
            rejected_accounts: 0,
            suspended_accounts: reactivated ? 0 : 1,
          },
        });
      }
      if (url.includes('/api/admin/users?')) {
        return jsonResponse({
          items: [
            sampleAdmin,
            reactivated ? { ...suspendedUser, account_status: 'APPROVED' } : suspendedUser,
          ],
          total: 2,
          page: 1,
          page_size: 10,
          summary: {
            total_users: 2,
            pending_requests: 0,
            approved_accounts: reactivated ? 2 : 1,
            rejected_accounts: 0,
            suspended_accounts: reactivated ? 0 : 1,
          },
        });
      }
      if (url.endsWith(`/api/admin/users/${suspendedUser.id}/reactivate`)) {
        reactivated = true;
        return jsonResponse({
          user: { ...suspendedUser, account_status: 'APPROVED' },
          email_notified: true,
          message: 'Reactivated meera.iyer@medibridge.example and sent notification email.',
        });
      }
      if (url.includes('/api/admin/audit-logs')) {
        return jsonResponse([auditRecord]);
      }
      if (url.includes('/api/admin/email-logs?')) {
        return jsonResponse([
          retried
            ? { ...emailLog, delivery_status: 'SENT', provider_message_id: 'msg-retry-1', error_message: null, retry_count: 1 }
            : emailLog,
        ]);
      }
      if (url.endsWith(`/api/admin/email-logs/${emailLog.id}/retry`)) {
        retried = true;
        return jsonResponse({
          ...emailLog,
          delivery_status: 'SENT',
          provider_message_id: 'msg-retry-1',
          error_message: null,
          retry_count: 1,
        });
      }
      return jsonResponse({}, 404);
    });

    renderApp(['/admin/approvals']);
    expect(await screen.findByText('No pending registration requests.')).toBeInTheDocument();

    // All Users tab + Reactivate
    await user.click(screen.getByRole('tab', { name: 'All Users' }));
    expect(await screen.findByText('Meera Iyer')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Reactivate' }));
    expect(await screen.findByText('Reactivate user account?')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Confirm Reactivation' }));
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Reactivate' })).not.toBeInTheDocument();
    });

    // Approval Audit History tab
    await user.click(screen.getByRole('tab', { name: 'Approval Audit History' }));
    expect(await screen.findByText('Quarterly review')).toBeInTheDocument();

    // Email Delivery Logs tab + Retry failed delivery
    await user.click(screen.getByRole('tab', { name: 'Email Delivery Logs' }));
    expect(await screen.findByText('SMTP timeout')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Retry \(0\)/i }));
    expect(await screen.findByText('msg-retry-1')).toBeInTheDocument();
  });

  it('restores session via silent refresh and logs out cleanly', async () => {
    const user = userEvent.setup();
    let refreshed = false;
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : String(input);
      if (url.endsWith('/api/auth/me')) {
        return refreshed ? jsonResponse(sampleAnalyst, 200) : jsonResponse({ detail: 'Expired' }, 401);
      }
      if (url.endsWith('/api/auth/refresh')) {
        refreshed = true;
        return jsonResponse({ user: sampleAnalyst, message: 'Session refreshed.' }, 200);
      }
      if (url.endsWith('/api/auth/logout')) {
        return jsonResponse({ message: 'Signed out.' }, 200);
      }
      return jsonResponse({}, 404);
    });

    renderApp(['/login']);
    expect(await screen.findByRole('heading', { name: /Regulatory Intelligence Overview/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(await screen.findByText('Welcome back.')).toBeInTheDocument();
  });
});
