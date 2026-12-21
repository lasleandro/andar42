import type { ComponentProps } from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '../../lib/utils'

// shadcn/ui's badge, with the role colours of the proposal (rules for the platform's agents, ai, team) and the status
// tags of the panel.
const badgeVariants = cva('inline-flex w-fit shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-bold [&>svg]:size-3',
  {
    variants: {
      variant: {
        rules: 'bg-mint-soft text-accent',
        ai: 'bg-ai-soft text-ai',
        team: 'bg-peach text-warning',
        outline: 'border border-line bg-surface text-ink-muted',
        danger: 'border border-danger bg-surface text-danger',
        // The panel's status tags: a deadline's risk, a paused project, a simulated run, a document link.
        success: 'border border-success bg-surface text-success',
        warning: 'border border-warning bg-surface text-warning',
        simulation: 'border border-accent-secondary bg-surface text-accent-secondary',
        link: 'border border-line bg-surface text-accent no-underline hover:border-accent focus-visible:ring-2 focus-visible:ring-focus outline-none',
      },
    },
    defaultVariants: { variant: 'rules' },
  })

function Badge({ className, variant, ...props }: ComponentProps<'span'> & VariantProps<typeof badgeVariants>) {
  return <span data-slot="badge" className={cn(badgeVariants({ variant }), className)} {...props} />
}

export { Badge, badgeVariants }
