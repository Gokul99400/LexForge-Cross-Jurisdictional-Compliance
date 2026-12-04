import { Link, useLocation } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Clock, MailCheck } from 'lucide-react';
import { AuthLayout } from '@/components/auth/AuthLayout';
import { Button } from '@/components/common/Button';

interface PendingLocationState {
  email?: string;
  adminNotified?: boolean;
  message?: string;
}

export default function RegistrationPending() {
  const location = useLocation();
  const state = (location.state as PendingLocationState | null) ?? null;

  return (
    <AuthLayout>
      <div className="card p-6 sm:p-8">
        <div className="mb-5 flex items-center gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-amber-50 text-warn">
            <Clock className="h-6 w-6" aria-hidden />
          </span>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-brand">LEXFORGE ACCESS</p>
            <h2 className="text-xl font-semibold text-ink">Registration submitted successfully.</h2>
          </div>
        </div>

        <p className="text-sm leading-relaxed text-muted">
          Your LexForge account is awaiting administrator approval. You will receive an email once your account has been approved.
        </p>

        <div className="mt-5 rounded-lg border border-line bg-canvas p-4 text-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium uppercase tracking-wide text-muted">Account status</span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
              PENDING_APPROVAL
            </span>
          </div>
          {state?.email && (
            <div className="mt-3 border-t border-line pt-3">
              <p className="text-xs text-muted">Submitted email</p>
              <p className="mt-0.5 font-medium text-ink">{state.email}</p>
            </div>
          )}
        </div>

        {state?.adminNotified === true && (
          <div
            role="status"
            className="mt-4 flex items-start gap-2.5 rounded-md border border-ok/30 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-900"
          >
            <MailCheck className="mt-0.5 h-4 w-4 shrink-0 text-ok" aria-hidden />
            <span>Administrator approval request notification has been dispatched.</span>
          </div>
        )}

        {state?.adminNotified === false && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded-md border border-warn/40 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden />
            <span>
              Your registration is saved as pending approval, but the automatic administrator email notification failed to send. An administrator can still review and approve your request from the approval queue.
            </span>
          </div>
        )}

        <div className="mt-6 flex items-center gap-2 rounded-md border border-line bg-white px-3.5 py-2.5 text-xs text-muted">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-teal" aria-hidden />
          <span>Access to LexForge workspaces is enabled only after administrator approval.</span>
        </div>

        <div className="mt-6 flex flex-col gap-2.5 border-t border-line pt-5 sm:flex-row">
          <Link to="/login" className="flex-1">
            <Button className="w-full py-2.5">Back to sign in</Button>
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
}
