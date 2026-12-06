import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { cn } from "@/lib/utils";

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])';

interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  /** center: dialog; right/left: drawer; top: command palette */
  placement?: "center" | "right" | "left" | "top";
  children: ReactNode;
  className?: string;
  hideTitle?: boolean;
}

/** An accessible modal: role=dialog, labelled, Esc and scrim close it, Tab stays inside, focus returns to the opener. */
export function Modal({ open, onClose, title, placement = "center", children, className, hideTitle = false }: ModalProps) {
  const box = useRef<HTMLDivElement>(null);
  const opener = useRef<Element | null>(null);

  useEffect(() => {
    if (!open) return;
    opener.current = document.activeElement;
    const node = box.current;
    const first = node?.querySelector<HTMLElement>("[data-autofocus]") ?? node?.querySelector<HTMLElement>(FOCUSABLE);
    (first ?? node)?.focus();
    return () => {
      if (opener.current instanceof HTMLElement) opener.current.focus();
    };
  }, [open]);

  if (!open) return null;

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "Escape") {
      event.stopPropagation();
      onClose();
      return;
    }
    if (event.key !== "Tab") return;
    const items = [...(box.current?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])].filter((el) => el.offsetParent !== null || el === document.activeElement);
    if (items.length === 0) {
      event.preventDefault();
      return;
    }
    const firstEl = items[0]!;
    const lastEl = items[items.length - 1]!;
    if (event.shiftKey && document.activeElement === firstEl) {
      event.preventDefault();
      lastEl.focus();
    } else if (!event.shiftKey && document.activeElement === lastEl) {
      event.preventDefault();
      firstEl.focus();
    }
  }

  const place = {
    center: "items-center justify-center p-4",
    top: "items-start justify-center p-4 pt-[12vh]",
    right: "items-stretch justify-end",
    left: "items-stretch justify-start",
  }[placement];
  const size = {
    center: "enter-pop w-full max-w-md rounded-md",
    top: "enter-pop w-full max-w-xl rounded-md",
    right: "enter-right h-dvh w-full max-w-md overflow-y-auto",
    left: "enter-left h-dvh w-full max-w-xs overflow-y-auto",
  }[placement];

  return (
    <div className={cn("no-print fixed inset-0 z-50 flex", place)} onKeyDown={onKeyDown}>
      <div className="absolute inset-0" style={{ background: "var(--scrim)" }} aria-hidden onClick={onClose} />
      <div
        ref={box}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        tabIndex={-1}
        className={cn("panel relative shadow-2xl", size, className)}
      >
        <div className={cn("flex items-center justify-between gap-3 border-b border-[var(--border)] px-4 py-3", hideTitle && "sr-only")}>
          <h2 className="text-sm font-semibold tracking-wide">{title}</h2>
          <button type="button" aria-label="Close" onClick={onClose} className="inline-flex size-8 items-center justify-center rounded-md text-[var(--muted)] hover:bg-[var(--panel-2)]">
            <X size={16} strokeWidth={1.5} aria-hidden />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
