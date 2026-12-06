import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";

/** Guards a destructive action: the safe choice (Cancel) has the focus. */
export function ConfirmDialog({
  open,
  title,
  body,
  confirmLabel,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  body: string;
  confirmLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <Modal open={open} onClose={onCancel} title={title}>
      <div className="space-y-4 p-4">
        <p className="text-sm text-[var(--muted)]">{body}</p>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onCancel} data-autofocus>
            Cancel
          </Button>
          <Button variant="danger" onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
