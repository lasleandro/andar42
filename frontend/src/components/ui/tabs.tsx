import type { ComponentProps } from 'react'
import { Tabs as TabsPrimitive } from 'radix-ui'
import { cn } from '../../lib/utils'

// shadcn/ui's tabs, on Andar 42's tokens. Radix gives the roles, the arrow keys and the panels' labels.
const Tabs = TabsPrimitive.Root

function TabsList({ className, ...props }: ComponentProps<typeof TabsPrimitive.List>) {
  return <TabsPrimitive.List className={cn('flex flex-wrap gap-1 border-b border-line', className)} {...props} />
}

function TabsTrigger({ className, ...props }: ComponentProps<typeof TabsPrimitive.Trigger>) {
  return <TabsPrimitive.Trigger className={cn(
    '-mb-px border-b-[3px] border-transparent px-3 py-2 text-sm font-bold text-ink-muted outline-none hover:text-navy focus-visible:ring-2 focus-visible:ring-focus data-[state=active]:border-accent data-[state=active]:text-navy',
    className)} {...props} />
}

function TabsContent({ className, ...props }: ComponentProps<typeof TabsPrimitive.Content>) {
  return <TabsPrimitive.Content className={cn('pt-4 outline-none', className)} {...props} />
}

export { Tabs, TabsContent, TabsList, TabsTrigger }
