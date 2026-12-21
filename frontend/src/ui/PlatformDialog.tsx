import { useLocale } from '../localeContext';
import { message } from '../messages';
import {
  useEffect,
  useId,
  useRef,
  type CSSProperties,
  type ReactNode,
  type RefObject,
} from 'react';
import { X } from 'lucide-react';

const modalStack: HTMLElement[] = [];

function focusableControls(dialog: HTMLElement) {
  return Array.from(dialog.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), a[href], summary, [tabindex]:not([tabindex="-1"])'))
    .filter(element => {
      for (let node: HTMLElement | null = element; node && node !== dialog; node = node.parentElement) {
        if (node instanceof HTMLDetailsElement && !node.open && element !== node.querySelector('summary')) return false;
        const style = getComputedStyle(node);
        if (node.hidden || node.hasAttribute('inert') || style.display === 'none' || style.visibility === 'hidden') return false;
      }
      return true;
    });
}

/** Whether something between `target` and the dialog can still scroll by `deltaY` (a wheel inside the dialog). */
function scrollsInside(target: EventTarget | null, dialog: HTMLElement, deltaY: number): boolean {
  for (let node = target instanceof Element ? target : null; node && dialog.contains(node); node = node.parentElement) {
    if (!(node instanceof HTMLElement) || node.scrollHeight <= node.clientHeight) continue;
    const overflow = getComputedStyle(node).overflowY;
    if (overflow !== 'auto' && overflow !== 'scroll') continue;
    if (deltaY < 0 ? node.scrollTop > 0 : node.scrollTop + node.clientHeight < node.scrollHeight) return true;
    if (node === dialog) break;
  }
  return false;
}

export function useModalBehavior(open: boolean, dialogRef: RefObject<HTMLElement | null>, onClose: () => void, initialFocus?: () => HTMLElement | null) {
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    if (!open || !dialogRef.current) return;
    const dialog = dialogRef.current;
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    modalStack.push(dialog);
    modalStack.sort((a, b) => a === b ? 0 : a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1);
    (initialFocus?.() ?? dialog).focus();
    const handleKeyDown = (event: KeyboardEvent) => {
      if (modalStack[modalStack.length - 1] !== dialog) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        closeRef.current();
      } else if (event.key === 'Tab') {
        const controls = focusableControls(dialog);
        const first = controls[0];
        const last = controls[controls.length - 1];
        if (!first) { event.preventDefault(); dialog.focus(); }
        else if (event.shiftKey && (document.activeElement === first || !controls.includes(document.activeElement as HTMLElement))) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && (document.activeElement === last || !controls.includes(document.activeElement as HTMLElement))) { event.preventDefault(); first.focus(); }
      }
    };
    const handleFocus = (event: FocusEvent) => {
      if (modalStack[modalStack.length - 1] === dialog && !dialog.contains(event.target as Node)) {
        (focusableControls(dialog)[0] ?? dialog).focus();
      }
    };
    // The page behind a modal never scrolls: a wheel inside the dialog scrolls the dialog's own content when it can,
    // and is otherwise stopped instead of chaining to the page; a touch drag outside the dialog is stopped too.
    const handleWheel = (event: WheelEvent) => {
      if (modalStack[modalStack.length - 1] !== dialog) return;
      if (!scrollsInside(event.target, dialog, event.deltaY)) event.preventDefault();
    };
    const handleTouchMove = (event: TouchEvent) => {
      if (modalStack[modalStack.length - 1] === dialog && !dialog.contains(event.target as Node)) event.preventDefault();
    };
    document.addEventListener('focusin', handleFocus);
    document.addEventListener('keydown', handleKeyDown);
    document.addEventListener('wheel', handleWheel, { passive: false });
    document.addEventListener('touchmove', handleTouchMove, { passive: false });
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('focusin', handleFocus);
      document.removeEventListener('wheel', handleWheel);
      document.removeEventListener('touchmove', handleTouchMove);
      const index = modalStack.lastIndexOf(dialog);
      if (index !== -1) modalStack.splice(index, 1);
      if (previous?.isConnected) previous.focus();
    };
  }, [open, dialogRef]);
}

interface PlatformDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  cancelLabel?: string;
  showCancel?: boolean;
  confirmDisabled?: boolean;
  destructive?: boolean;
  maxWidth?: number | string;
  maxHeight?: number | string;
  height?: number | string;
  children?: ReactNode;
  /** Id of a field inside the dialog that takes the focus on open instead of the Cancel button (a required field). */
  initialFocusId?: string;
  onCancel: () => void;
  onConfirm: () => void;
}

export default function PlatformDialog({
  open,
  title,
  description,
  confirmLabel,
  cancelLabel,
  showCancel = true,
  confirmDisabled = false,
  destructive = false,
  maxWidth = 560,
  maxHeight = '85vh',
  height,
  children,
  initialFocusId,
  onCancel,
  onConfirm,
}: PlatformDialogProps) {
  const { locale } = useLocale();
  const titleId = useId();
  const descriptionId = useId();
  const cancelRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLElement>(null);

  useModalBehavior(open, dialogRef, onCancel, () => (initialFocusId ? document.getElementById(initialFocusId) : null) ?? cancelRef.current);

  if (!open) return null;

  const actionButton: CSSProperties = {
    alignItems: 'center',
    border: '1px solid var(--color-line)',
    borderRadius: 'var(--radius-control)',
    cursor: 'pointer',
    display: 'inline-flex',
    fontSize: 12,
    fontWeight: 650,
    justifyContent: 'center',
    minWidth: 92,
    padding: '8px 12px',
  };

  return (
    <div
      role="presentation"
      onMouseDown={event => {
        if (event.target === event.currentTarget) onCancel();
      }}
      style={{
        alignItems: 'center',
        background: 'color-mix(in srgb, var(--color-ink) 35%, transparent)',
        display: 'flex',
        inset: 0,
        justifyContent: 'center',
        padding: 20,
        position: 'fixed',
        zIndex: 1000,
      }}
    >
      <section
        ref={dialogRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        style={{
          background: 'var(--color-surface)',
          border: '1px solid var(--color-line)',
          borderRadius: 'var(--radius-panel)',
          boxShadow: '0 20px 60px color-mix(in srgb, var(--color-ink) 22%, transparent)',
          color: 'var(--color-ink)',
          display: height ? 'flex' : undefined,
          flexDirection: height ? 'column' : undefined,
          height,
          maxWidth,
          maxHeight,
          overflow: 'hidden',
          padding: 24,
          width: '100%',
        }}
      >
        <div style={{ alignItems: 'start', display: 'flex', gap: 12 }}>
          <div style={{ flex: 1 }}>
            <h2 id={titleId} style={{ fontSize: 18, margin: 0 }}>
              {title}
            </h2>
            <p
              id={descriptionId}
              style={{
                color: 'var(--color-ink-muted)',
                fontSize: 12,
                lineHeight: 1.55,
                margin: '7px 0 0',
              }}
            >
              {description}
            </p>
          </div>
          <button
            type="button"
            aria-label={message(locale, 'shared.dialog.close')}
            onClick={onCancel}
            style={{
              background: 'transparent',
              border: 0,
              color: 'var(--color-ink-muted)',
              cursor: 'pointer',
              padding: 2,
            }}
          >
            <X size={17} />
          </button>
        </div>
        {children && <div style={{ flex: height ? 1 : undefined, marginTop: 14, overflowY: height ? 'auto' : undefined, paddingRight: height ? 4 : undefined }}>{children}</div>}
        <div
          style={{
            display: 'flex',
            gap: 8,
            justifyContent: 'flex-end',
            marginTop: 16,
            flexShrink: 0,
          }}
        >
          {showCancel && (
          <button
            ref={cancelRef}
            type="button"
            onClick={onCancel}
            style={{
              ...actionButton,
              background: 'transparent',
              color: 'var(--color-ink-muted)',
            }}
          >
            {cancelLabel ?? message(locale, 'shared.dialog.cancel')}
          </button>
          )}
          <button
            type="button"
            disabled={confirmDisabled}
            onClick={onConfirm}
            style={{
              ...actionButton,
              background: destructive ? 'var(--color-danger)' : 'var(--color-accent)',
              borderColor: destructive ? 'color-mix(in srgb, var(--color-danger) 70%, var(--color-line))' : 'var(--color-accent)',
              color: 'var(--color-on-accent)',
              cursor: confirmDisabled ? 'not-allowed' : 'pointer',
              opacity: confirmDisabled ? 0.55 : 1,
            }}
          >
            {confirmLabel}
          </button>
        </div>
      </section>
    </div>
  );
}
