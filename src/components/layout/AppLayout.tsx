import { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import * as Dialog from '@radix-ui/react-dialog';
import { AppSidebar } from './AppSidebar';
import { TopNavbar } from './TopNavbar';

export function AppLayout() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return (
    <div className="min-h-full">
      <aside className="no-print fixed inset-y-0 left-0 z-40 hidden w-64 lg:block"><AppSidebar /></aside>
      <Dialog.Root open={open} onOpenChange={setOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="no-print fixed inset-0 z-50 bg-slate-900/50 lg:hidden" />
          <Dialog.Content className="no-print fixed inset-y-0 left-0 z-50 w-64 focus:outline-none lg:hidden">
            <Dialog.Title className="sr-only">Navigation menu</Dialog.Title>
            <Dialog.Description className="sr-only">Main navigation</Dialog.Description>
            <AppSidebar onNavigate={() => setOpen(false)} />
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      <div className="lg-offset lg:pl-64">
        <TopNavbar onMenu={() => setOpen(true)} />
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6"><Outlet /></main>
      </div>
    </div>
  );
}
