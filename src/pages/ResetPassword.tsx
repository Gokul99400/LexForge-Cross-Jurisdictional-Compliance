import { useEffect, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import { AuthLayout } from '@/components/auth/AuthLayout';
import { PasswordInput } from '@/components/auth/PasswordInput';
import { Button } from '@/components/common/Button';
import { Field } from '@/components/common/FormControls';
import { ApiError, resetPassword, validateResetToken } from '@/services/authService';
import { evaluatePasswordStrength } from '@/utils/authValidation';

export default function ResetPassword() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token')?.trim() ?? '';

  const [checkingToken, setCheckingToken] = useState(true);
  const [tokenValid, setTokenValid] = useState(false);
  const [tokenMessage, setTokenMessage] = useState<string | null>(null);

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errors, setErrors] = useState<{ newPassword?: string; confirmPassword?: string }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    async function check() {
      if (!token) {
        if (active) {
          setTokenValid(false);
          setTokenMessage('Missing password reset token.');
          setCheckingToken(false);
        }
        return;
      }
      try {
        const res = await validateResetToken(token);
        if (active) {
          setTokenValid(res.valid);
          setTokenMessage(res.valid ? null : res.message);
        }
      } catch {
        if (active) {
          setTokenValid(false);
          setTokenMessage('Unable to validate password reset link.');
        }
      } finally {
        if (active) setCheckingToken(false);
      }
    }
    void check();
    return () => {
      active = false;
    };
  }, [token]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const next: { newPassword?: string; confirmPassword?: string } = {};
    if (!evaluatePasswordStrength(newPassword).isValid) {
      next.newPassword = 'Password does not meet all security requirements.';
    }
    if (!confirmPassword) {
      next.confirmPassword = 'Confirm your new password.';
    } else if (confirmPassword !== newPassword) {
      next.confirmPassword = 'Passwords do not match.';
    }
    setErrors(next);
    if (Object.keys(next).length > 0) return;

    setSubmitting(true);
    try {
      const msg = await resetPassword(token, newPassword);
      setSuccessMessage(msg);
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError('Unable to reset password. Please request a new reset link.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout>
      <div className="card p-6 sm:p-8">
        <div className="mb-6">
          <p className="text-xs font-semibold uppercase tracking-wider text-brand">LEXFORGE</p>
          <h2 className="mt-1.5 text-2xl font-semibold text-ink">Set a new password.</h2>
          <p className="mt-1 text-sm text-muted">
            Choose a strong password for your LexForge account.
          </p>
        </div>

        {checkingToken ? (
          <div className="flex items-center justify-center gap-2 py-8 text-sm text-muted" role="status">
            <Loader2 className="h-4 w-4 animate-spin text-brand" aria-hidden />
            <span>Validating reset link…</span>
          </div>
        ) : successMessage ? (
          <div className="space-y-5">
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-md border border-ok/30 bg-emerald-50 px-3.5 py-3 text-sm text-emerald-900"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-ok" aria-hidden />
              <span>{successMessage}</span>
            </div>
            <Link to="/login" className="block">
              <Button className="w-full py-2.5">Continue to sign in</Button>
            </Link>
          </div>
        ) : !tokenValid ? (
          <div className="space-y-5">
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-md border border-danger/30 bg-red-50 px-3.5 py-3 text-sm text-red-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden />
              <span>{tokenMessage ?? 'This password reset link is invalid or has expired.'}</span>
            </div>
            <Link to="/forgot-password" className="block">
              <Button variant="secondary" className="w-full py-2.5">Request a new reset link</Button>
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            {formError && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-md border border-danger/30 bg-red-50 px-3.5 py-2.5 text-sm text-red-900"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden />
                <span>{formError}</span>
              </div>
            )}

            <Field label="New password" required error={errors.newPassword}>
              {(id) => (
                <PasswordInput
                  id={id}
                  name="newPassword"
                  autoComplete="new-password"
                  placeholder="Enter a strong new password"
                  showStrength
                  value={newPassword}
                  onChange={(e) => {
                    setNewPassword(e.target.value);
                    if (errors.newPassword) setErrors((p) => ({ ...p, newPassword: undefined }));
                  }}
                />
              )}
            </Field>

            <Field label="Confirm new password" required error={errors.confirmPassword}>
              {(id) => (
                <PasswordInput
                  id={id}
                  name="confirmPassword"
                  autoComplete="new-password"
                  placeholder="Re-enter your new password"
                  value={confirmPassword}
                  onChange={(e) => {
                    setConfirmPassword(e.target.value);
                    if (errors.confirmPassword) setErrors((p) => ({ ...p, confirmPassword: undefined }));
                  }}
                />
              )}
            </Field>

            <Button type="submit" disabled={submitting} className="mt-2 w-full py-2.5">
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                  <span>Updating password…</span>
                </>
              ) : (
                'Reset password'
              )}
            </Button>
          </form>
        )}
      </div>
    </AuthLayout>
  );
}
