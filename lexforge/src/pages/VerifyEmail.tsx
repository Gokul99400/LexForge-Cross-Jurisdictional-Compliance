import { useEffect, useRef, useState, type ClipboardEvent, type FormEvent, type KeyboardEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, AlertTriangle, ArrowLeft, CheckCircle2, Loader2, MailCheck, RefreshCw } from 'lucide-react';
import { AuthLayout } from '@/components/auth/AuthLayout';
import { Button } from '@/components/common/Button';
import { Field } from '@/components/common/FormControls';
import {
  ApiError,
  getEmailVerificationStatus,
  resendVerificationOtp,
  verifyEmailOtp,
} from '@/services/authService';
import { isValidEmail } from '@/utils/authValidation';

interface VerifyLocationState {
  email?: string;
  verificationEmailSent?: boolean;
  message?: string;
}

const OTP_LENGTH = 6;

export default function VerifyEmail() {
  const location = useLocation();
  const navigate = useNavigate();
  const state = (location.state as VerifyLocationState | null) ?? null;

  const initialEmail = state?.email?.trim().toLowerCase() ?? '';
  const [email, setEmail] = useState(initialEmail);
  const [editingEmail, setEditingEmail] = useState(!initialEmail);
  const [digits, setDigits] = useState<string[]>(Array(OTP_LENGTH).fill(''));
  const [cooldown, setCooldown] = useState(state?.verificationEmailSent === false ? 0 : 60);

  const [emailError, setEmailError] = useState<string | undefined>();
  const [formError, setFormError] = useState<string | null>(null);
  const [deliveryWarning, setDeliveryWarning] = useState<string | null>(
    state?.verificationEmailSent === false
      ? 'We could not deliver your verification email automatically. Click Resend OTP below to try sending a new code.'
      : null,
  );
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);

  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const navTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (navTimerRef.current !== null) {
        window.clearTimeout(navTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!initialEmail || !isValidEmail(initialEmail)) return;
    let active = true;
    void getEmailVerificationStatus(initialEmail)
      .then((status) => {
        if (!active) return;
        setCooldown(status.cooldown_seconds);
      })
      .catch(() => {
        // Ignore status sync failure; default cooldown still applies
      });
    return () => {
      active = false;
    };
  }, [initialEmail]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(() => {
      setCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  const handleDigitChange = (index: number, raw: string) => {
    const cleaned = raw.replace(/\D/g, '');
    if (!cleaned) {
      const next = [...digits];
      next[index] = '';
      setDigits(next);
      return;
    }

    if (cleaned.length > 1) {
      const next = [...digits];
      for (let offset = 0; offset < cleaned.length && index + offset < OTP_LENGTH; offset += 1) {
        next[index + offset] = cleaned[offset];
      }
      setDigits(next);
      const nextFocus = Math.min(OTP_LENGTH - 1, index + cleaned.length);
      inputRefs.current[nextFocus]?.focus();
      return;
    }

    const next = [...digits];
    next[index] = cleaned;
    setDigits(next);
    if (index < OTP_LENGTH - 1) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handleKeyDown = (index: number, e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace') {
      if (digits[index]) {
        const next = [...digits];
        next[index] = '';
        setDigits(next);
      } else if (index > 0) {
        const next = [...digits];
        next[index - 1] = '';
        setDigits(next);
        inputRefs.current[index - 1]?.focus();
      }
      e.preventDefault();
    } else if (e.key === 'ArrowLeft' && index > 0) {
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === 'ArrowRight' && index < OTP_LENGTH - 1) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handlePaste = (e: ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, OTP_LENGTH);
    if (!pasted) return;
    const next = Array(OTP_LENGTH).fill('');
    for (let i = 0; i < pasted.length; i += 1) {
      next[i] = pasted[i];
    }
    setDigits(next);
    const focusIdx = Math.min(OTP_LENGTH - 1, pasted.length - 1);
    inputRefs.current[focusIdx]?.focus();
  };

  const otpCode = digits.join('');

  const handleVerify = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setInfoMessage(null);
    setEmailError(undefined);

    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail || !isValidEmail(normalizedEmail)) {
      setEmailError('Enter the valid work email address you registered with.');
      setEditingEmail(true);
      return;
    }

    if (!/^\d{6}$/.test(otpCode)) {
      setFormError('Enter the full six-digit numeric verification code.');
      return;
    }

    setVerifying(true);
    try {
      const result = await verifyEmailOtp({ email: normalizedEmail, otp: otpCode });
      setSuccessMessage(
        'Email verified successfully. Your registration request has been sent to the administrator for approval.',
      );
      navTimerRef.current = window.setTimeout(() => {
        navigate('/registration-pending', {
          replace: true,
          state: {
            email: result.user.email,
            adminNotified: result.admin_notified,
            message: result.message,
          },
        });
      }, 450);
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError('Unable to verify your email right now. Please try again.');
      }
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async () => {
    setFormError(null);
    setInfoMessage(null);
    setDeliveryWarning(null);
    setEmailError(undefined);

    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail || !isValidEmail(normalizedEmail)) {
      setEmailError('Enter your registered work email address to resend the code.');
      setEditingEmail(true);
      return;
    }

    setResending(true);
    try {
      const res = await resendVerificationOtp(normalizedEmail);
      if (res.email_sent) {
        setInfoMessage(res.message);
        setDigits(Array(OTP_LENGTH).fill(''));
        inputRefs.current[0]?.focus();
      } else {
        setDeliveryWarning(res.message);
      }
      setCooldown(res.cooldown_seconds);
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError('Unable to resend verification code. Please try again.');
      }
    } finally {
      setResending(false);
    }
  };

  return (
    <AuthLayout>
      <div className="card p-6 sm:p-8">
        <div className="mb-6">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-brand">
            <MailCheck className="h-4 w-4" aria-hidden />
            <span>LEXFORGE EMAIL VERIFICATION</span>
          </div>
          <h2 className="mt-2 text-2xl font-semibold text-ink">Verify Your Email Address</h2>
          <p className="mt-1.5 text-sm leading-relaxed text-muted">
            We sent a six-digit verification code to your registered email address. Enter the code to continue with your account approval request.
          </p>
        </div>

        {deliveryWarning && !successMessage && (
          <div
            role="alert"
            className="mb-4 flex items-start gap-2.5 rounded-md border border-warn/40 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden />
            <span>{deliveryWarning}</span>
          </div>
        )}

        {infoMessage && !successMessage && (
          <div
            role="status"
            className="mb-4 flex items-start gap-2.5 rounded-md border border-brand/20 bg-blue-50 px-3.5 py-2.5 text-xs text-blue-950"
          >
            <MailCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand" aria-hidden />
            <span>{infoMessage}</span>
          </div>
        )}

        {formError && (
          <div
            role="alert"
            className="mb-4 flex items-start gap-2.5 rounded-md border border-danger/30 bg-red-50 px-3.5 py-2.5 text-sm text-red-900"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden />
            <span>{formError}</span>
          </div>
        )}

        {successMessage ? (
          <div
            role="status"
            className="flex items-start gap-2.5 rounded-md border border-ok/30 bg-emerald-50 px-4 py-3 text-sm text-emerald-950"
          >
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-ok" aria-hidden />
            <span>{successMessage}</span>
          </div>
        ) : (
          <form onSubmit={handleVerify} noValidate className="space-y-5">
            {editingEmail ? (
              <Field label="Registered work email" required error={emailError}>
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
                      if (emailError) setEmailError(undefined);
                    }}
                  />
                )}
              </Field>
            ) : (
              <div className="flex items-center justify-between gap-2 rounded-lg border border-line bg-canvas px-3.5 py-2.5 text-sm">
                <div className="min-w-0">
                  <p className="text-xs text-muted">Verification email</p>
                  <p className="truncate font-medium text-ink">{email}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setEditingEmail(true)}
                  className="text-xs font-medium text-brand hover:underline"
                >
                  Change
                </button>
              </div>
            )}

            <div>
              <span className="label">Six-digit verification code</span>
              <div className="mt-1.5 grid grid-cols-6 gap-2" role="group" aria-label="Six-digit verification code">
                {digits.map((digit, index) => (
                  <input
                    key={index}
                    ref={(el) => {
                      inputRefs.current[index] = el;
                    }}
                    type="text"
                    inputMode="numeric"
                    autoComplete={index === 0 ? 'one-time-code' : 'off'}
                    maxLength={1}
                    aria-label={`Digit ${index + 1} of ${OTP_LENGTH}`}
                    value={digit}
                    onChange={(e) => handleDigitChange(index, e.target.value)}
                    onKeyDown={(e) => handleKeyDown(index, e)}
                    onPaste={handlePaste}
                    disabled={verifying}
                    className="h-12 w-full rounded-md border border-line bg-white text-center font-mono text-lg font-semibold text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20 disabled:bg-slate-50"
                  />
                ))}
              </div>
              <p className="meta mt-2">Code expires 5 minutes after issue. Maximum 5 attempts per code.</p>
            </div>

            <Button type="submit" disabled={verifying} className="w-full py-2.5">
              {verifying ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                  <span>Verifying email…</span>
                </>
              ) : (
                'Verify Email'
              )}
            </Button>

            <div className="flex items-center justify-between gap-2 border-t border-line pt-4 text-xs">
              <span className="text-muted">Did not receive the code?</span>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={resending || cooldown > 0}
                onClick={() => void handleResend()}
              >
                <RefreshCw className={`h-3.5 w-3.5 ${resending ? 'animate-spin' : ''}`} aria-hidden />
                {resending
                  ? 'Sending…'
                  : cooldown > 0
                    ? `Resend OTP (${cooldown}s)`
                    : 'Resend OTP'}
              </Button>
            </div>
          </form>
        )}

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
