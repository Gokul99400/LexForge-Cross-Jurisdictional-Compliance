import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { Loader2, Scale } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';

export function ProtectedRoute() {
  const { user, isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 text-ink" role="status">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand text-white">
            <Scale className="h-5 w-5" aria-hidden />
          </span>
          <span className="text-lg font-semibold tracking-wide">LEXFORGE</span>
        </div>
        <div className="mt-4 flex items-center gap-2 text-sm text-muted">
          <Loader2 className="h-4 w-4 animate-spin text-brand" aria-hidden />
          <span>Verifying session…</span>
        </div>
      </div>
    );
  }

  if (!isAuthenticated || !user?.email_verified || user?.account_status !== 'APPROVED') {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return <Outlet />;
}
