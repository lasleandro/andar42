import type { ComponentProps } from 'react'
import { cn } from '../../lib/utils'

// shadcn/ui's textarea, on Andar 42's tokens.
function Textarea({ className, ...props }: ComponentProps<'textarea'>) {
  return <textarea data-slot="textarea" className={cn(
    'flex min-h-16 w-full min-w-0 rounded-control border border-line bg-surface px-3 py-2 text-sm text-ink outline-none placeholder:text-ink-muted focus-visible:border-focus focus-visible:ring-2 focus-visible:ring-focus/30 disabled:opacity-50 aria-invalid:border-danger',
    className)} {...props} />
}

export { Textarea }
