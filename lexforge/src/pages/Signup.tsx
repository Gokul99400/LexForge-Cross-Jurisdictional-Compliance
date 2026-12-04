import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, Loader2 } from 'lucide-react';
import { AuthLayout } from '@/components/auth/AuthLayout';
import { PasswordInput } from '@/components/auth/PasswordInput';
import { Button } from '@/components/common/Button';
import { Field } from '@/components/common/FormControls';
import { useAuth } from '@/hooks/useAuth';
import { ApiError } from '@/services/authService';
import { evaluatePasswordStrength, isValidEmail } from '@/utils/authValidation';

interface SignupErrors {
  fullName?: string;
  email?: string;
  organisation?: string;
  password?: string;
  confirmPassword?: string;
  terms?: string;
}

export default function Signup() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [organisation, setOrganisation] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [acceptedTerms, setAcceptedTerms] = useState(false);

  const [errors, setErrors] = useState<SignupErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const validate = (): SignupErrors => {
    const next: SignupErrors = {};
    if (fullName.trim().length < 2) {
      next.fullName = 'Full name must be at least 2 characters.';
    }
    if (!email.trim()) {
      next.email = 'Work email is required.';
    } else if (!isValidEmail(email)) {
      next.email = 'Enter a valid work email address.';
    }
    if (organisation.trim().length < 2) {
      next.organisation = 'Organisation name must be at least 2 characters.';
    }
    const strength = evaluatePasswordStrength(password);
    if (!strength.isValid) {
      next.password = 'Password does not meet all security requirements.';
    }
    if (!confirmPassword) {
      next.confirmPassword = 'Confirm your password.';
    } else if (confirmPassword !== password) {
      next.confirmPassword = 'Passwords do not match.';
    }
    if (!acceptedTerms) {
      next.terms = 'You must acknowledge the terms and privacy notice to continue.';
    }
    return next;
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const validationErrors = validate();
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) return;

    setSubmitting(true);
    try {
      const normalizedEmail = email.trim().toLowerCase();
      const result = await register({
        full_name: fullName.trim(),
        email: normalizedEmail,
        organisation: organisation.trim(),
        password,
      });
      navigate('/verify-email', {
        replace: true,
        state: {
          email: result.user.email,
          verificationEmailSent: result.verification_email_sent,
          message: result.message,
        },
      });
    } catch (err) {
      if (err instanceof ApiError && err.code === 'OTP_EMAIL_DELIVERY_FAILED') {
        navigate('/verify-email', {
          replace: true,
          state: {
            email: email.trim().toLowerCase(),
            verificationEmailSent: false,
            message: err.message,
          },
        });
        return;
      }
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError('Unable to create your account right now. Please try again.');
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
          <h2 className="mt-1.5 text-2xl font-semibold text-ink">Create your LexForge account.</h2>
          <p className="mt-1 text-sm text-muted">
            New accounts are provisioned with Analyst access for your organisation.
          </p>
        </div>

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
          <Field label="Full name" required error={errors.fullName}>
            {(id) => (
              <input
                id={id}
                name="fullName"
                type="text"
                autoComplete="name"
                placeholder="Dr. Priya Nair"
                className="input"
                value={fullName}
                onChange={(e) => {
                  setFullName(e.target.value);
                  if (errors.fullName) setErrors((p) => ({ ...p, fullName: undefined }));
                }}
              />
            )}
          </Field>

          <Field label="Work email" required error={errors.email}>
            {(id) => (
              <input
                id={id}
                name="email"
                type="email"
                autoComplete="email"
                placeholder="priya.nair@medibridge.example"
                className="input"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (errors.email) setErrors((p) => ({ ...p, email: undefined }));
                }}
              />
            )}
          </Field>

          <Field label="Organisation" required error={errors.organisation}>
            {(id) => (
              <input
                id={id}
                name="organisation"
                type="text"
                autoComplete="organization"
                placeholder="MediBridge International Healthcare"
                className="input"
                value={organisation}
                onChange={(e) => {
                  setOrganisation(e.target.value);
                  if (errors.organisation) setErrors((p) => ({ ...p, organisation: undefined }));
                }}
              />
            )}
          </Field>

          <Field label="Password" required error={errors.password}>
            {(id) => (
              <PasswordInput
                id={id}
                name="password"
                autoComplete="new-password"
                placeholder="Create a strong password"
                showStrength
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (errors.password) setErrors((p) => ({ ...p, password: undefined }));
                }}
              />
            )}
          </Field>

          <Field label="Confirm password" required error={errors.confirmPassword}>
            {(id) => (
              <PasswordInput
                id={id}
                name="confirmPassword"
                autoComplete="new-password"
                placeholder="Re-enter your password"
                value={confirmPassword}
                onChange={(e) => {
                  setConfirmPassword(e.target.value);
                  if (errors.confirmPassword) setErrors((p) => ({ ...p, confirmPassword: undefined }));
                }}
              />
            )}
          </Field>

          <div>
            <label className="flex cursor-pointer items-start gap-2.5 text-xs leading-relaxed text-muted">
              <input
                type="checkbox"
                checked={acceptedTerms}
                onChange={(e) => {
                  setAcceptedTerms(e.target.checked);
                  if (errors.terms) setErrors((p) => ({ ...p, terms: undefined }));
                }}
                className="mt-0.5 h-4 w-4 shrink-0 rounded border-line accent-brand"
              />
              <span>
                I acknowledge the LexForge Terms of Service and Privacy Policy, and understand that automated findings require qualified legal review.
              </span>
            </label>
            {errors.terms && (
              <p className="mt-1 text-xs text-danger" role="alert">
                {errors.terms}
              </p>
            )}
          </div>

          <Button type="submit" disabled={submitting} className="mt-2 w-full py-2.5">
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                <span>Creating account…</span>
              </>
            ) : (
              'Create Account'
            )}
          </Button>
        </form>

        <p className="mt-6 border-t border-line pt-5 text-center text-sm text-muted">
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-brand hover:text-blue-700 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </AuthLayout>
  );
}
