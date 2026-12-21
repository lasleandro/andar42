import type { ComponentProps } from 'react'
import { cn } from '../../lib/utils'

// shadcn/ui's table, on Andar 42's tokens: a bordered frame that scrolls sideways on a narrow screen, a mint header.
function Table({ className, ...props }: ComponentProps<'table'>) {
  return <div data-slot="table-container" className="relative w-full overflow-x-auto rounded-panel border border-line">
    <table data-slot="table" className={cn('w-full caption-bottom text-left text-sm', className)} {...props} />
  </div>
}

function TableHeader({ className, ...props }: ComponentProps<'thead'>) {
  return <thead data-slot="table-header" className={cn('bg-mint-soft text-accent', className)} {...props} />
}

function TableBody({ className, ...props }: ComponentProps<'tbody'>) {
  return <tbody data-slot="table-body" className={className} {...props} />
}

function TableRow({ className, ...props }: ComponentProps<'tr'>) {
  return <tr data-slot="table-row" className={cn('border-t border-line bg-surface first:border-t-0 [thead_&]:bg-transparent', className)} {...props} />
}

function TableHead({ className, ...props }: ComponentProps<'th'>) {
  return <th data-slot="table-head" className={cn('px-3 py-2 font-bold whitespace-nowrap', className)} {...props} />
}

function TableCell({ className, ...props }: ComponentProps<'td'>) {
  return <td data-slot="table-cell" className={cn('px-3 py-2.5', className)} {...props} />
}

export { Table, TableBody, TableCell, TableHead, TableHeader, TableRow }
