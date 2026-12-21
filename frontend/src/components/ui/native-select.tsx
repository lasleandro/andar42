import type { ComponentProps } from 'react'
import { ChevronDown } from 'lucide-react'
import { cn } from '../../lib/utils'

// shadcn/ui's native select, on Andar 42's tokens: the browser's own select (its keyboard, screen reader and mobile
// picker), styled like the input.
function NativeSelect({ className, ...props }: ComponentProps<'select'>) {
  return <span data-slot="native-select-wrapper" className="relative inline-flex w-full min-w-0 items-center">
    <select data-slot="native-select" className={cn(
      'h-9 w-full min-w-0 appearance-none rounded-control border border-line bg-surface py-0 pr-8 pl-3 text-sm text-ink outline-none focus-visible:border-focus focus-visible:ring-2 focus-visible:ring-focus/30 disabled:opacity-50 aria-invalid:border-danger',
      className)} {...props} />
    <ChevronDown size={14} aria-hidden="true" className="pointer-events-none absolute right-2.5 text-ink-muted" />
  </span>
}

export { NativeSelect }
