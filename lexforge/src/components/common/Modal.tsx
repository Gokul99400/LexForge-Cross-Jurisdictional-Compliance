import type { ReactNode } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { X } from 'lucide-react';
import { cn } from '@/utils/cn';

interface Props { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: string; children: ReactNode; side?: 'center' | 'right'; wide?: boolean; footer?: ReactNode }
/** Accessible modal / right-hand drawer (focus trap, Esc to close, labelled). */
export function Modal({ open, onOpenChange, title, description, children, side = 'center', wide, footer }: Props) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="no-print fixed inset-0 z-50 bg-slate-900/40" />
        <Dialog.Content
          aria-describedby={description ? undefined : undefined}
          className={cn('no-print fixed z-50 flex flex-col bg-white shadow-xl focus:outline-none',
            side === 'right' ? cn('inset-y-0 right-0 w-full', wide ? 'max-w-2xl' : 'max-w-lg') : cn('left-1/2 top-1/2 max-h-[90vh] w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 rounded-lg', wide ? 'max-w-2xl' : 'max-w-lg'))}>
          <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
            <div>
              <Dialog.Title className="text-base font-semibold">{title}</Dialog.Title>
              <Dialog.Description className={description ? 'mt-1 text-sm text-muted' : 'sr-only'}>{description ?? title}</Dialog.Description>
            </div>
            <Dialog.Close aria-label="Close" className="rounded-md p-1 text-muted hover:bg-slate-100"><X className="h-4 w-4" /></Dialog.Close>
          </div>
          <div className="flex-1 overflow-y-auto px-5 py-4">{children}</div>
          {footer && <div className="flex justify-end gap-2 border-t border-line px-5 py-3">{footer}</div>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
