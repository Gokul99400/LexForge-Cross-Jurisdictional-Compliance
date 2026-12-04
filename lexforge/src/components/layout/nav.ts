import { BarChart3, BookOpen, FileText, FlaskConical, FolderCog, GitCompareArrows, LayoutDashboard, MessageSquareText, Network, ScrollText, Search, Settings, ShieldCheck, type LucideIcon } from 'lucide-react';
import type { UserRole } from '@/types';

export interface NavItem { label: string; to: string; icon: LucideIcon; adminOnly?: boolean; roles?: UserRole[] }
export const navItems: NavItem[] = [
  { label: 'Overview', to: '/dashboard', icon: LayoutDashboard },
  { label: 'Legal Corpus', to: '/legal-corpus', icon: BookOpen },
  { label: 'Document Management', to: '/admin/documents', icon: FolderCog, roles: ['ADMIN', 'LEGAL_REVIEWER'] },
  { label: 'Feature Analysis', to: '/feature-analysis', icon: FlaskConical },
  { label: 'AI Legal Assistant', to: '/assistant', icon: MessageSquareText },
  { label: 'Evidence Explorer', to: '/evidence', icon: Search },
  { label: 'Conflict Matrix', to: '/conflicts', icon: GitCompareArrows },
  { label: 'Architecture Designer', to: '/architecture', icon: Network },
  { label: 'Compliance Policies', to: '/policies', icon: ScrollText },
  { label: 'Amendment Simulator', to: '/amendments', icon: BarChart3 },
  { label: 'Reports', to: '/reports', icon: FileText },
  { label: 'User Approvals', to: '/admin/approvals', icon: ShieldCheck, adminOnly: true },
  { label: 'Settings', to: '/settings', icon: Settings },
];
