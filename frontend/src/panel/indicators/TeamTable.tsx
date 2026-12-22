import { useMemo } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, Bot } from 'lucide-react'
import { createSortedRowModel, rowSortingFeature, sortFn_alphanumeric, sortFn_text, tableFeatures, useTable,
  type ColumnDef } from '@tanstack/react-table'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../../components/ui/table'
import { cn } from '../../lib/utils'
import { useLocale, type Locale } from '../../localeContext'
import { message, type MessageKey } from '../../messages'
import type { Answer, Value } from '../../services/indicators'
import { labelOr } from '../labels'
import { formatHours, formatNumber, formatRate } from './format'

// The team's numbers (roadmap MR2 step 4): one row per person or agent, sorted by name, never by a number.

export const PERSON_KEYS = ['tasks_decided', 'tasks_on_time_rate', 'time_to_decide', 'open_load_by_age', 'tasks_reassigned_away'] as const
export const AGENT_KEYS = ['agent_steps', 'agent_failures'] as const
export type TeamKey = (typeof PERSON_KEYS)[number] | (typeof AGENT_KEYS)[number]

export type MemberRow = { key: string; name: string; kind: 'user' | 'agent'; values: Partial<Record<TeamKey, Value>>; reasons: Record<string, number> }

/** The rows of the team: each answer grouped by member, merged by member. */
export function teamRows(answers: Partial<Record<TeamKey, Answer>>): MemberRow[] {
  const rows = new Map<string, MemberRow>()
  for (const [key, answer] of Object.entries(answers) as [TeamKey, Answer][]) {
    for (const row of answer.series ?? []) {
      if (row.key === null) continue
      const member = String(row.key)
      const found = rows.get(member) ?? { key: member, name: row.label ?? member, kind: row.kind === 'agent' ? 'agent' : 'user', values: {}, reasons: {} }
      found.values[key] = row.value
      if (key === 'tasks_decided' && row.reasons) found.reasons = row.reasons
      rows.set(member, found)
    }
  }
  return [...rows.values()].sort((a, b) => a.name.localeCompare(b.name))
}

const features = tableFeatures({
  rowSortingFeature,
  sortedRowModel: createSortedRowModel(),
  sortFns: { alphanumeric: sortFn_alphanumeric, text: sortFn_text },
})

function reasonsText(locale: Locale, reasons: Record<string, number>): string {
  return Object.entries(reasons).map(([reason, count]) =>
    `${labelOr(locale, `panel.assign.reason.${reason}`, reason)} (${count})`).join(', ')
}

type Cell = { id: string; header: MessageKey; person: boolean; read: (row: MemberRow) => number | null; show: (locale: Locale, row: MemberRow) => string }

const CELLS: Cell[] = [
  { id: 'decided', header: 'reports.team.col.decided', person: true, read: r => r.values.tasks_decided?.count ?? null,
    show: (l, r) => formatNumber(l, r.values.tasks_decided?.count ?? 0) },
  { id: 'onTime', header: 'reports.team.col.onTime', person: true, read: r => r.values.tasks_on_time_rate?.rate ?? null,
    show: (l, r) => formatRate(l, r.values.tasks_on_time_rate?.rate) },
  { id: 'toDecide', header: 'reports.team.col.toDecide', person: true, read: r => r.values.time_to_decide?.median ?? null,
    show: (l, r) => formatHours(l, r.values.time_to_decide?.median) },
  { id: 'open', header: 'reports.team.col.open', person: true, read: r => r.values.open_load_by_age?.count ?? null,
    show: (l, r) => formatNumber(l, r.values.open_load_by_age?.count ?? 0) },
  { id: 'away', header: 'reports.team.col.away', person: true, read: r => r.values.tasks_reassigned_away?.count ?? null,
    show: (l, r) => formatNumber(l, r.values.tasks_reassigned_away?.count ?? 0) },
  { id: 'steps', header: 'reports.team.col.steps', person: false, read: r => r.values.agent_steps?.count ?? null,
    show: (l, r) => formatNumber(l, r.values.agent_steps?.count ?? 0) },
  { id: 'failures', header: 'reports.team.col.failures', person: false, read: r => r.values.agent_failures?.count ?? null,
    show: (l, r) => formatNumber(l, r.values.agent_failures?.count ?? 0) },
]

function columns(locale: Locale, onOpen: (row: MemberRow) => void): ColumnDef<typeof features, MemberRow>[] {
  return [
    { id: 'member', accessorFn: row => row.name, sortFn: 'text', header: () => message(locale, 'reports.team.col.member'),
      cell: ({ row }) => <button type="button" onClick={() => onOpen(row.original)}
        aria-label={message(locale, 'reports.team.open', { name: row.original.name })}
        className="flex items-center gap-1.5 rounded-control font-bold text-navy outline-none hover:text-accent focus-visible:ring-2 focus-visible:ring-focus">
        {row.original.kind === 'agent' && <Bot size={14} aria-hidden="true" className="text-ai" />}
        {row.original.name}
        {row.original.kind === 'agent' && <span className="text-xs font-semibold text-ai">{message(locale, 'reports.team.agent')}</span>}
      </button> },
    ...CELLS.map((cell): ColumnDef<typeof features, MemberRow> => ({
      id: cell.id, accessorFn: row => cell.read(row) ?? -1, sortFn: 'alphanumeric', header: () => message(locale, cell.header),
      cell: ({ row }) => (row.original.kind === 'agent') === !cell.person ? cell.show(locale, row.original) : '' })),
    { id: 'reasons', accessorFn: row => reasonsText(locale, row.reasons), enableSorting: false,
      header: () => message(locale, 'reports.team.col.reasons'),
      cell: ({ row }) => <span className="text-xs text-ink-muted">{reasonsText(locale, row.original.reasons)}</span> },
  ]
}

export default function TeamTable({ rows, onOpen }: { rows: MemberRow[]; onOpen: (row: MemberRow) => void }) {
  const { locale } = useLocale()
  const columnDefs = useMemo(() => columns(locale, onOpen), [locale, onOpen])
  const table = useTable({ features, columns: columnDefs, data: rows, initialState: { sorting: [] } })
  return <Table aria-label={message(locale, 'reports.team.label')}>
    <TableHeader>
      {table.getHeaderGroups().map(group => <TableRow key={group.id}>
        {group.headers.map(header => {
          const sorted = header.column.getIsSorted()
          const Icon = sorted === 'asc' ? ArrowUp : sorted === 'desc' ? ArrowDown : ArrowUpDown
          return <TableHead key={header.id} scope="col" aria-sort={sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : undefined}>
            {header.column.getCanSort()
              ? <button type="button" onClick={header.column.getToggleSortingHandler()} className="flex items-center gap-1 rounded-control outline-none focus-visible:ring-2 focus-visible:ring-focus">
                <table.FlexRender header={header} /><Icon size={12} aria-hidden="true" className={cn(!sorted && 'opacity-40')} /></button>
              : <table.FlexRender header={header} />}
          </TableHead>
        })}
      </TableRow>)}
    </TableHeader>
    <TableBody>
      {table.getRowModel().rows.map(row => <TableRow key={row.id} className="bg-surface hover:bg-surface-raised">
        {row.getAllCells().map(cell => <TableCell key={cell.id}><table.FlexRender cell={cell} /></TableCell>)}
      </TableRow>)}
      {rows.length === 0 && <TableRow><TableCell colSpan={CELLS.length + 2} className="py-6 text-center text-ink-muted">
        {message(locale, 'reports.team.empty')}</TableCell></TableRow>}
    </TableBody>
  </Table>
}
