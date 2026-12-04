import type { AuthUser } from '@/types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ?? '';
const CSRF_COOKIE_NAME = 'lexforge_csrf_token';

export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

function readCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = document.cookie.match(new RegExp(`(?:^|; )${escaped}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

export async function parseErrorPayload(res: Response): Promise<{ message: string; code?: string }> {
  try {
    const data = await res.json();
    const code = typeof data?.code === 'string' ? data.code : undefined;
    if (typeof data?.detail === 'string') return { message: data.detail, code };
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      return { message: String(data.detail[0].msg), code };
    }
    if (typeof data?.message === 'string') return { message: data.message, code };
  } catch {
    // Non-JSON response
  }
  return { message: res.statusText || 'Request failed' };
}

export async function parseErrorMessage(res: Response): Promise<string> {
  const parsed = await parseErrorPayload(res);
  return parsed.message;
}

let refreshPromise: Promise<AuthUser | null> | null = null;

export async function rawFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const method = (init.method ?? 'GET').toUpperCase();
  const headers = new Headers(init.headers);

  if (init.body && !(typeof FormData !== 'undefined' && init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = readCookie(CSRF_COOKIE_NAME);
    if (csrf) {
      headers.set('X-CSRF-Token', csrf);
    }
  }

  return fetch(`${API_BASE}${path}`, {
    ...init,
    method,
    headers,
    credentials: 'include',
  });
}

export async function refreshSession(): Promise<AuthUser | null> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await rawFetch('/api/auth/refresh', { method: 'POST' });
        if (!res.ok) return null;
        const data = (await res.json()) as { user: AuthUser };
        return data.user;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  allowRefresh = true,
): Promise<T> {
  let res = await rawFetch(path, init);

  if (res.status === 401 && allowRefresh) {
    const refreshedUser = await refreshSession();
    if (refreshedUser) {
      res = await rawFetch(path, init);
    }
  }

  if (!res.ok) {
    const parsed = await parseErrorPayload(res);
    throw new ApiError(parsed.message, res.status, parsed.code);
  }
  return (await res.json()) as T;
}

export async function requestBlob(path: string, init: RequestInit = {}): Promise<Blob> {
  let res = await rawFetch(path, init);
  if (res.status === 401) {
    const refreshedUser = await refreshSession();
    if (refreshedUser) res = await rawFetch(path, init);
  }
  if (!res.ok) throw new ApiError(await parseErrorMessage(res), res.status);
  return res.blob();
}

export async function requestText(path: string, init: RequestInit = {}): Promise<string> {
  let res = await rawFetch(path, init);
  if (res.status === 401) {
    const refreshedUser = await refreshSession();
    if (refreshedUser) res = await rawFetch(path, init);
  }
  if (!res.ok) throw new ApiError(await parseErrorMessage(res), res.status);
  return res.text();
}
