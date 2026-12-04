import { NavLink, useNavigate } from 'react-router-dom';
import { Building2, LogOut, Scale, Settings } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { cn } from '@/utils/cn';
import { formatUserRole, getUserInitials } from '@/utils/user';
import { navItems } from './nav';

export function AppSidebar({ onNavigate }: { onNavigate?: () => void }) {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const initials = getUserInitials(user?.full_name);
  const visibleNav = navItems.filter((item) =>
    (!item.adminOnly || user?.role === 'ADMIN') && (!item.roles || item.roles.includes(user?.role ?? 'ANALYST')),
  );

  const handleLogout = async () => {
    await logout();
    onNavigate?.();
    navigate('/login', { replace: true });
  };

  return (
    <div className="flex h-full flex-col bg-sidebar text-slate-300">
      <div className="flex items-center gap-2.5 px-5 py-5">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand text-white"><Scale className="h-4 w-4" aria-hidden /></span>
        <span className="text-base font-semibold tracking-wide text-white">LEXFORGE</span>
      </div>
      <nav aria-label="Primary" className="flex-1 space-y-0.5 overflow-y-auto px-3 py-2">
        {visibleNav.map(({ label, to, icon: Icon }) => (
          <NavLink key={to} to={to} onClick={onNavigate}
            className={({ isActive }) => cn('flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors', isActive ? 'bg-brand text-white' : 'hover:bg-white/5 hover:text-white')}>
            <Icon className="h-4 w-4 shrink-0" aria-hidden /> {label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-white/10 p-3">
        <div className="mb-3 flex items-center gap-2 rounded-md bg-white/5 px-3 py-2">
          <Building2 className="h-4 w-4 shrink-0 text-teal" aria-hidden />
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-white">{user?.organisation ?? 'Workspace'}</p>
            <p className="truncate text-xs text-slate-400">Workspace</p>
          </div>
        </div>
        <div className="flex items-center gap-2 px-1">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal text-xs font-semibold text-white" aria-hidden>{initials}</span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-white">{user?.full_name ?? 'Authenticated User'}</p>
            <p className="truncate text-xs text-slate-400">{formatUserRole(user?.role)}</p>
          </div>
          <button aria-label="Open settings" className="rounded-md p-1.5 hover:bg-white/10" onClick={() => { navigate('/settings'); onNavigate?.(); }}><Settings className="h-4 w-4" /></button>
          <button aria-label="Sign out" title="Sign out" className="rounded-md p-1.5 text-slate-300 hover:bg-white/10 hover:text-white" onClick={() => void handleLogout()}><LogOut className="h-4 w-4" /></button>
        </div>
      </div>
    </div>
  );
}
