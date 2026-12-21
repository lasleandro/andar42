import type { ComponentProps } from 'react'
import { X } from 'lucide-react'
import { Dialog as DialogPrimitive } from 'radix-ui'
import { cn } from '../../lib/utils'

// shadcn/ui's dialog, on Andar 42's tokens. Radix keeps the focus inside, closes on Escape and labels the dialog.
const Dialog = DialogPrimitive.Root
const DialogTrigger = DialogPrimitive.Trigger

function DialogContent({ className, children, closeLabel, ...props }: ComponentProps<typeof DialogPrimitive.Content> & { closeLabel: string }) {
  return <DialogPrimitive.Portal>
    <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-navy/40" />
    <DialogPrimitive.Content data-slot="dialog-content" className={cn(
      'fixed top-1/2 left-1/2 z-50 flex max-h-[90vh] w-[calc(100%-2rem)] max-w-4xl -translate-x-1/2 -translate-y-1/2 flex-col gap-4 overflow-y-auto rounded-panel border border-line bg-surface p-6 text-ink shadow-xl outline-none',
      className)} {...props}>
      {children}
      <DialogPrimitive.Close aria-label={closeLabel}
        className="absolute top-4 right-4 rounded-control p-1 text-ink-muted hover:bg-mint-soft hover:text-navy focus-visible:ring-2 focus-visible:ring-focus outline-none">
        <X size={18} aria-hidden="true" />
      </DialogPrimitive.Close>
    </DialogPrimitive.Content>
  </DialogPrimitive.Portal>
}

function DialogTitle({ className, ...props }: ComponentProps<typeof DialogPrimitive.Title>) {
  return <DialogPrimitive.Title className={cn('pr-8 text-2xl font-extrabold tracking-tight text-navy', className)} {...props} />
}

function DialogDescription({ className, ...props }: ComponentProps<typeof DialogPrimitive.Description>) {
  return <DialogPrimitive.Description className={cn('text-ink-muted', className)} {...props} />
}

export { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger }
