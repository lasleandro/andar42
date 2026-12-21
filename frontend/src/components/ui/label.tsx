import type { ComponentProps } from 'react'
import { Label as LabelPrimitive } from 'radix-ui'
import { cn } from '../../lib/utils'

// shadcn/ui's label, on Andar 42's tokens.
function Label({ className, ...props }: ComponentProps<typeof LabelPrimitive.Root>) {
  return <LabelPrimitive.Root data-slot="label" className={cn(
    'flex select-none items-center gap-2 text-sm font-semibold text-navy peer-disabled:cursor-not-allowed peer-disabled:opacity-50',
    className)} {...props} />
}

export { Label }
