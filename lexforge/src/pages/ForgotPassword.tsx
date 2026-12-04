import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2, Terminal } from 'lucide-react';
import { AuthLayout } from '@/components/auth/AuthLayout';
import { Button } from '@/components/common/Button';
import { Field } from '@/components/common/FormControls';
import { ApiError, fetchDevResetPreview, requestPasswordReset } from '@/services/authService';
import { isValidEmail } from '@/utils/authValidation';

export default function ForgotPassword() {
  const [email, setEmail] = useState('');
  const [emailError, setEmailError] = useState<string | undefined>();
  const [formError, setFormError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [devPreviewUrl, setDevPreviewUrl] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSuccessMessage(null);
    setDevPreviewUrl(null);

    if (!email.trim()) {
      setEmailError('Registered email is required.');
      return;
    }
    if (!isValidEmail(email)) {
      setEmailError('Enter a valid email address.');
      return;
    }

    setEmailError(undefined);
    setSubmitting(true);
    try {
      const message = await requestPasswordReset(email.trim().toLowerCase());
      setSuccessMessage(message);
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError('Unable to process password reset request. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const inspectDevMailbox = async () => {
    const preview = await fetchDevResetPreview();
    if (preview?.available && preview.reset_url) {
      setDevPreviewUrl(preview.reset_url);
    }
  };

  return (
    <AuthLayout>
      <div className="card p-6 sm:p-8">
        <div className="mb-6">
          <p className="text-xs font-semibold uppercase tracking-wider text-brand">LEXFORGE</p>
          <h2 className="mt-1.5 text-2xl font-semibold text-ink">Reset your password.</h2>
          <p className="mt-1 text-sm text-muted">
            Enter your registered work email and we will send a single-use password reset link.
          </p>
        </div>

        {successMessage && (
          <div
            role="status"
            className="mb-5 space-y-3 rounded-md border border-ok/30 bg-emerald-50 px-3.5 py-3 text-sm text-emerald-900"
          >
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-ok" aria-hidden />
              <span>{successMessage}</span>
            </div>
            {import.meta.env.DEV && (
              <div className="border-t border-emerald-200 pt-2 text-xs text-emerald-800">
                <button
                  type="button"
                  onClick={inspectDevMailbox}
                  className="inline-flex items-center gap-1.5 font-medium underline hover:text-emerald-950"
                >
                  <Terminal className="h-3.5 w-3.5" aria-hidden />
                  Inspect local development reset mailbox
                </button>
                {devPreviewUrl && (
                  <div className="mt-2 break-all rounded bg-white/80 p-2">
                    <Link to={devPreviewUrl.replace(/^https?:\/\/[^/]+/, '')} className="font-medium text-brand underline">
                      Open reset link
                    </Link>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {formError && (
          <div
            role="alert"
            className="mb-5 flex items-start gap-2.5 rounded-md border border-danger/30 bg-red-50 px-3.5 py-2.5 text-sm text-red-900"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden />
            <span>{formError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <Field label="Registered email" required error={emailError}>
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
                  if (emailError) setEmailError(undefined);
                }}
              />
            )}
          </Field>

          <Button type="submit" disabled={submitting} className="w-full py-2.5">
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                <span>Sending reset link…</span>
              </>
            ) : (
              'Send password reset link'
            )}
          </Button>
        </form>

        <p className="mt-6 border-t border-line pt-5 text-center text-sm">
          <Link to="/login" className="inline-flex items-center gap-1.5 font-medium text-brand hover:text-blue-700 hover:underline">
            <ArrowLeft className="h-4 w-4" aria-hidden />
            Back to sign in
          </Link>
        </p>
      </div>
    </AuthLayout>
  );
}
