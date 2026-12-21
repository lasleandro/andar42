import type { ComponentProps } from 'react'
import { cn } from '../../lib/utils'

// shadcn/ui's input, on Andar 42's tokens.
function Input({ className, type, ...props }: ComponentProps<'input'>) {
  return <input type={type} data-slot="input" className={cn(
    'h-9 w-full min-w-0 rounded-control border border-line bg-surface px-3 text-sm text-ink outline-none placeholder:text-ink-muted focus-visible:border-focus focus-visible:ring-2 focus-visible:ring-focus/30 disabled:opacity-50 aria-invalid:border-danger',
    className)} {...props} />
}

export { Input }
