import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '@/hooks/useAuth';

export function DocumentReviewRoute() {
  const { user, isAuthenticated, isLoading } = useAuth();

  if (isLoading) return null;
  if (!isAuthenticated || user?.account_status !== 'APPROVED') return <Navigate to="/login" replace />;
  if (user.role !== 'ADMIN' && user.role !== 'LEGAL_REVIEWER') return <Navigate to="/legal-corpus" replace />;
  return <Outlet />;
}
