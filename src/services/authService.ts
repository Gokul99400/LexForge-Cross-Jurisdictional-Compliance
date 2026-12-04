import type {
  AuthUser,
  EmailVerificationStatus,
  LoginPayload,
  RegisterPayload,
  RegisterResult,
  ResendOtpResult,
  VerifyEmailPayload,
  VerifyEmailResult,
} from '@/types';
import { ApiError, parseErrorMessage, rawFetch, refreshSession, requestJson } from './apiClient';

export { ApiError, refreshSession };

export async function registerUser(payload: RegisterPayload): Promise<RegisterResult> {
  return requestJson<RegisterResult>(
    '/api/auth/register',
    { method: 'POST', body: JSON.stringify(payload) },
    false,
  );
}

export async function verifyEmailOtp(payload: VerifyEmailPayload): Promise<VerifyEmailResult> {
  return requestJson<VerifyEmailResult>(
    '/api/auth/verify-email',
    { method: 'POST', body: JSON.stringify(payload) },
    false,
  );
}

export async function resendVerificationOtp(email: string): Promise<ResendOtpResult> {
  return requestJson<ResendOtpResult>(
    '/api/auth/resend-otp',
    { method: 'POST', body: JSON.stringify({ email }) },
    false,
  );
}

export async function getEmailVerificationStatus(email: string): Promise<EmailVerificationStatus> {
  const qs = new URLSearchParams({ email: email.trim().toLowerCase() });
  return requestJson<EmailVerificationStatus>(
    `/api/auth/email-verification-status?${qs.toString()}`,
    { method: 'GET' },
    false,
  );
}

export async function loginUser(payload: LoginPayload): Promise<AuthUser> {
  const data = await requestJson<{ user: AuthUser; message: string }>(
    '/api/auth/login',
    { method: 'POST', body: JSON.stringify(payload) },
    false,
  );
  return data.user;
}

export async function logoutUser(): Promise<void> {
  const res = await rawFetch('/api/auth/logout', { method: 'POST' });
  if (!res.ok && res.status !== 401) {
    throw new ApiError(await parseErrorMessage(res), res.status);
  }
}

export async function getCurrentUser(): Promise<AuthUser | null> {
  try {
    return await requestJson<AuthUser>('/api/auth/me', { method: 'GET' }, true);
  } catch (err) {
    if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
      return null;
    }
    throw err;
  }
}

export async function requestPasswordReset(email: string): Promise<string> {
  const data = await requestJson<{ message: string }>(
    '/api/auth/forgot-password',
    { method: 'POST', body: JSON.stringify({ email }) },
    false,
  );
  return data.message;
}

export async function validateResetToken(token: string): Promise<{ valid: boolean; message: string }> {
  return requestJson<{ valid: boolean; message: string }>(
    '/api/auth/reset-password/validate',
    { method: 'POST', body: JSON.stringify({ token }) },
    false,
  );
}

export async function resetPassword(token: string, newPassword: string): Promise<string> {
  const data = await requestJson<{ message: string }>(
    '/api/auth/reset-password',
    { method: 'POST', body: JSON.stringify({ token, new_password: newPassword }) },
    false,
  );
  return data.message;
}

export async function fetchDevResetPreview(): Promise<{
  available: boolean;
  email?: string;
  reset_url?: string;
  expires_at?: string;
  message?: string;
} | null> {
  try {
    const res = await rawFetch('/api/auth/dev/reset-preview', { method: 'GET' });
    if (!res.ok) return null;
    return (await res.json()) as {
      available: boolean;
      email?: string;
      reset_url?: string;
      expires_at?: string;
      message?: string;
    };
  } catch {
    return null;
  }
}
