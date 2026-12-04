import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import { AuthLayout } from '@/components/auth/AuthLayout';
import { PasswordInput } from '@/components/auth/PasswordInput';
import { Button } from '@/components/common/Button';
import { Field } from '@/components/common/FormControls';
import { useAuth } from '@/hooks/useAuth';
import { ApiError } from '@/services/authService';
import { isValidEmail } from '@/utils/authValidation';

interface LocationState {
  from?: { pathname: string; search?: string; hash?: string };
  message?: string;
  registeredEmail?: string;
}

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const state = (location.state as LocationState | null) ?? null;

  const [email, setEmail] = useState(state?.registeredEmail ?? '');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [formErrorCode, setFormErrorCode] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const destination = state?.from
    ? `${state.from.pathname}${state.from.search ?? ''}${state.from.hash ?? ''}`
    : '/dashboard';

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setFormErrorCode(null);

    const errors: { email?: string; password?: string } = {};
    if (!email.trim()) {
      errors.email = 'Email address is required.';
    } else if (!isValidEmail(email)) {
      errors.email = 'Enter a valid email address.';
    }
    if (!password) {
      errors.password = 'Password is required.';
    }

    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    try {
      await login({
        email: email.trim().toLowerCase(),
        password,
        remember_me: rememberMe,
      });
      navigate(destination === '/login' ? '/dashboard' : destination, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
        setFormErrorCode(err.code ?? null);
      } else {
        setFormError('Unable to reach the authentication service. Please try again.');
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
          <h2 className="mt-1.5 text-2xl font-semibold text-ink">Welcome back.</h2>
          <p className="mt-1 text-sm text-muted">
            Sign in to access your regulatory intelligence workspace.
          </p>
        </div>

        {state?.message && !formError && (
          <div
            role="status"
            className="mb-5 flex items-start gap-2.5 rounded-md border border-ok/30 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-900"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-ok" aria-hidden />
            <span>{state.message}</span>
          </div>
        )}

        {formError && (
          <div
            role="alert"
            className="mb-5 flex items-start gap-2.5 rounded-md border border-danger/30 bg-red-50 px-3.5 py-2.5 text-sm text-red-900"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden />
            <div>
              <span>{formError}</span>
              {formErrorCode === 'EMAIL_NOT_VERIFIED' && (
                <div className="mt-1.5">
                  <Link
                    to="/verify-email"
                    state={{ email: email.trim().toLowerCase() }}
                    className="text-xs font-semibold text-brand underline hover:text-blue-700"
                  >
                    Verify your email address now
                  </Link>
                </div>
              )}
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <Field label="Email address" required error={fieldErrors.email}>
            {(id) => (
              <input
                id={id}
                name="email"
                type="email"
                autoComplete="email"
                placeholder="name@medibridge.example"
                className="input"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (fieldErrors.email) setFieldErrors((prev) => ({ ...prev, email: undefined }));
                }}
              />
            )}
          </Field>

          <Field label="Password" required error={fieldErrors.password}>
            {(id) => (
              <PasswordInput
                id={id}
                name="password"
                autoComplete="current-password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (fieldErrors.password) setFieldErrors((prev) => ({ ...prev, password: undefined }));
                }}
              />
            )}
          </Field>

          <div className="flex items-center justify-between gap-2 pt-1">
            <label className="flex cursor-pointer items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
                className="h-4 w-4 rounded border-line accent-brand"
              />
              <span>Remember me</span>
            </label>
            <Link
              to="/forgot-password"
              className="text-sm font-medium text-brand hover:text-blue-700 hover:underline"
            >
              Forgot password?
            </Link>
          </div>

          <Button type="submit" disabled={submitting} className="mt-2 w-full py-2.5">
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                <span>Signing in…</span>
              </>
            ) : (
              'Sign in'
            )}
          </Button>
        </form>

        <p className="mt-6 border-t border-line pt-5 text-center text-sm text-muted">
          Need an account?{' '}
          <Link to="/signup" className="font-medium text-brand hover:text-blue-700 hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </AuthLayout>
  );
}
