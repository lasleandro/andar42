import type { ComponentProps } from 'react'
import { cn } from '../../lib/utils'

// A vertical timeline on Andar 42's tokens, in the shadcn/ui style (shadcn ships none): a mint rail with a dot per
// event. Used by the case history, the network's hand-offs, the flow's path and the console's trail.
function Timeline({ className, ...props }: ComponentProps<'ol'>) {
  return <ol data-slot="timeline" className={cn('flex flex-col gap-3 border-l-2 border-mint pl-[18px]', className)} {...props} />
}

function TimelineItem({ className, ...props }: ComponentProps<'li'>) {
  return <li data-slot="timeline-item" className={cn(
    'relative flex flex-col before:absolute before:top-1.5 before:-left-6 before:size-2.5 before:rounded-full before:bg-accent before:content-[""]',
    className)} {...props} />
}

export { Timeline, TimelineItem }
