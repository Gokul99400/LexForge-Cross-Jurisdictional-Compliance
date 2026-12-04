import { Fragment, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import * as Menu from '@radix-ui/react-dropdown-menu';
import { Bell, ChevronRight, HelpCircle, LogOut, Menu as MenuIcon, Search, Settings } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { formatUserRole, getUserInitials } from '@/utils/user';
import { navItems } from './nav';
import { Modal } from '@/components/common/Modal';

export function TopNavbar({ onMenu }: { onMenu: () => void }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [q, setQ] = useState('');
  const [help, setHelp] = useState(false);
  const [notes, setNotes] = useState(false);
  const visibleNav = navItems.filter((n) => !n.adminOnly || user?.role === 'ADMIN');
  const current = visibleNav.find((n) => pathname.startsWith(n.to));
  const orgLabel = user?.organisation ?? 'MediBridge Healthcare';
  const initials = getUserInitials(user?.full_name);
  const crumbs = [{ label: orgLabel, to: '/dashboard' }, ...(current ? [{ label: current.label, to: current.to }] : [{ label: 'Analysis', to: pathname }])];
  const results = q ? visibleNav.filter((n) => n.label.toLowerCase().includes(q.toLowerCase())) : [];

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <header className="no-print sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-white/95 px-4 py-3 backdrop-blur sm:px-6">
      <button className="rounded-md p-2 hover:bg-slate-100 lg:hidden" aria-label="Open navigation menu" onClick={onMenu}><MenuIcon className="h-5 w-5" /></button>
      <nav aria-label="Breadcrumb" className="hidden min-w-0 items-center gap-1 text-sm sm:flex">
        {crumbs.map((c, i) => (
          <Fragment key={c.label}>
            {i > 0 && <ChevronRight className="h-3.5 w-3.5 text-slate-400" aria-hidden />}
            {i === crumbs.length - 1 ? <span className="truncate font-medium" aria-current="page">{c.label}</span> : <Link className="text-muted hover:text-ink" to={c.to}>{c.label}</Link>}
          </Fragment>
        ))}
      </nav>
      <span className="hidden rounded-full bg-teal/10 px-2.5 py-1 text-xs font-medium text-teal md:inline">{orgLabel} · {formatUserRole(user?.role)}</span>
      <div className="relative ml-auto w-full max-w-xs">
        <label htmlFor="global-search" className="sr-only">Search pages</label>
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" aria-hidden />
        <input id="global-search" className="input pl-9" placeholder="Jump to a page…" value={q} onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && results[0]) { navigate(results[0].to); setQ(''); } if (e.key === 'Escape') setQ(''); }} />
        {results.length > 0 && (
          <ul className="card absolute left-0 right-0 top-11 z-40 p-1">
            {results.map((r) => <li key={r.to}><button className="w-full rounded px-3 py-2 text-left text-sm hover:bg-slate-100" onClick={() => { navigate(r.to); setQ(''); }}>{r.label}</button></li>)}
          </ul>
        )}
      </div>
      <button className="relative rounded-md p-2 text-muted hover:bg-slate-100" aria-label="Notifications" onClick={() => setNotes(true)}><Bell className="h-5 w-5" /><span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-danger" /></button>
      <button className="rounded-md p-2 text-muted hover:bg-slate-100" aria-label="Help" onClick={() => setHelp(true)}><HelpCircle className="h-5 w-5" /></button>
      <Menu.Root>
        <Menu.Trigger aria-label="User menu" className="flex h-8 w-8 items-center justify-center rounded-full bg-teal text-xs font-semibold text-white">{initials}</Menu.Trigger>
        <Menu.Portal>
          <Menu.Content align="end" className="card z-50 min-w-56 p-1.5 text-sm">
            <div className="border-b border-line px-3 py-2">
              <p className="truncate font-medium text-ink">{user?.full_name}</p>
              <p className="truncate text-xs text-muted">{user?.email}</p>
              <p className="mt-0.5 truncate text-xs text-teal">{user?.organisation} · {formatUserRole(user?.role)}</p>
            </div>
            <Menu.Item onSelect={() => navigate('/settings')} className="mt-1 flex cursor-pointer items-center gap-2 rounded px-3 py-2 outline-none data-[highlighted]:bg-slate-100">
              <Settings className="h-4 w-4 text-muted" aria-hidden />
              <span>Profile &amp; settings</span>
            </Menu.Item>
            <Menu.Item onSelect={() => void handleLogout()} className="flex cursor-pointer items-center gap-2 rounded px-3 py-2 text-danger outline-none data-[highlighted]:bg-red-50">
              <LogOut className="h-4 w-4" aria-hidden />
              <span>Sign out</span>
            </Menu.Item>
          </Menu.Content>
        </Menu.Portal>
      </Menu.Root>
      <Modal open={help} onOpenChange={setHelp} title="Help" description="How to use LexForge">
        <ul className="list-disc space-y-2 pl-5 text-sm text-muted">
          <li>Authentication and session management run through the FastAPI backend. Regulatory workspace modules still use local prototype data until Stage 3 RAG integration.</li>
          <li>Findings are examples for investigation, not verified legal conclusions.</li>
          <li>Start with <strong>Feature Analysis</strong>, then explore Conflicts, Architecture and Policies.</li>
        </ul>
      </Modal>
      <Modal open={notes} onOpenChange={setNotes} title="Notifications" description="Workspace notifications">
        <ul className="space-y-3 text-sm">
          <li>3 evidence records are waiting for legal interpretation review.</li>
          <li>Conflict CF-004 is unresolved and needs an assigned reviewer.</li>
          <li>Policy POL-002 was submitted for review.</li>
        </ul>
      </Modal>
    </header>
  );
}
