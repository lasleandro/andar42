import { useLocale } from '../localeContext'
import { message as translate, productMessage, type MessageDescriptor } from '../messages'
import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Info, X, XCircle } from 'lucide-react';

export type ToastVariant = 'success' | 'error' | 'info';

export type ToastContent = string | MessageDescriptor;

interface Toast {
  id: number;
  variant: ToastVariant;
  message: ToastContent;
}

interface ToastContextValue {
  success: (message: ToastContent) => void;
  error: (message: ToastContent) => void;
  info: (message: ToastContent) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

// Errors linger longer than success/info -- they usually need to be read and
// acted on, not just glimpsed as confirmation something happened.
const DISMISS_MS: Record<ToastVariant, number> = { success: 4000, info: 4000, error: 7000 };

const VARIANT_ICON: Record<ToastVariant, React.ComponentType<{ size?: number; color?: string; style?: React.CSSProperties }>> = { success: CheckCircle2, error: XCircle, info: Info };
const VARIANT_COLOR: Record<ToastVariant, string> = { success: 'var(--color-success)', error: 'var(--color-danger)', info: 'var(--color-accent-secondary)' };

// Single shared confirmation-toast primitive, mounted once at the app root
// (main.tsx) so every screen gets the same success/error/info feedback
// mechanism instead of each component inventing its own inline banner state.
export function ToastProvider({ children }: { children: React.ReactNode }) {
  const { locale } = useLocale();
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(0);
  const timers = useRef<Map<number, number>>(new Map());
  useEffect(() => () => {
    timers.current.forEach(timer => window.clearTimeout(timer));
    timers.current.clear();
  }, []);

  const dismiss = useCallback((id: number) => {
    setToasts(current => current.filter(toast => toast.id !== id));
    const timer = timers.current.get(id);
    if (timer !== undefined) {
      window.clearTimeout(timer);
      timers.current.delete(id);
    }
  }, []);

  const show = useCallback((variant: ToastVariant, message: ToastContent) => {
    const id = nextId.current++;
    setToasts(current => [...current, { id, variant, message }]);
    const timer = window.setTimeout(() => dismiss(id), DISMISS_MS[variant]);
    timers.current.set(id, timer);
  }, [dismiss]);

  const value = React.useMemo<ToastContextValue>(() => ({
    success: message => show('success', message),
    error: message => show('error', message),
    info: message => show('info', message),
  }), [show]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        role="region"
        aria-label={translate(locale, 'shared.toast.region')}
        style={{
          position: 'fixed', bottom: 20, right: 20, zIndex: 1000,
          display: 'flex', flexDirection: 'column', gap: 8, width: 340, maxWidth: 'calc(100vw - 40px)',
        }}
      >
        {toasts.map(toast => {
          const Icon = VARIANT_ICON[toast.variant];
          const color = VARIANT_COLOR[toast.variant];
          return (
            <div
              key={toast.id}
              role={toast.variant === 'error' ? 'alert' : 'status'}
              style={{
                display: 'flex', alignItems: 'flex-start', gap: 10,
                background: 'var(--color-surface)', border: '1px solid var(--color-line)', borderLeft: `4px solid ${color}`,
                borderRadius: 'var(--radius-control)', padding: '12px 14px',
                boxShadow: '0 8px 24px color-mix(in srgb, var(--color-ink) 16%, transparent)',
              }}
            >
              <Icon size={16} color={color} style={{ flexShrink: 0, marginTop: 1 }} />
              <span style={{ flex: 1, fontSize: 13, color: 'var(--color-ink)', lineHeight: 1.4 }}>{typeof toast.message === 'string' ? toast.message : productMessage(locale, toast.message.key, toast.message.args)}</span>
              <button
                type="button"
                onClick={() => dismiss(toast.id)}
                aria-label={translate(locale, 'shared.toast.close')}
                style={{ background: 'none', border: 0, color: 'var(--color-ink-muted)', cursor: 'pointer', padding: 2, flexShrink: 0, display: 'flex' }}
              >
                <X size={13} />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within a ToastProvider');
  return ctx;
}
