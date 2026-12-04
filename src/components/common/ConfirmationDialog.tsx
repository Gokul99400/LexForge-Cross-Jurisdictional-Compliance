import { Modal } from './Modal';
import { Button } from './Button';

interface Props { open: boolean; onOpenChange: (o: boolean) => void; title: string; description: string; confirmLabel?: string; onConfirm: () => void }
export function ConfirmationDialog({ open, onOpenChange, title, description, confirmLabel = 'Delete', onConfirm }: Props) {
  return (
    <Modal open={open} onOpenChange={onOpenChange} title={title} description={description}
      footer={<><Button variant="secondary" onClick={() => onOpenChange(false)}>Cancel</Button><Button variant="danger" onClick={() => { onConfirm(); onOpenChange(false); }}>{confirmLabel}</Button></>}>
      <p className="text-sm text-muted">This only affects demo data stored in this browser session.</p>
    </Modal>
  );
}
