import { useMemo, useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, Bookmark, Search, X } from 'lucide-react'
import { createSortedRowModel, rowSortingFeature, sortFn_alphanumeric, sortFn_text, tableFeatures, useTable,
  type ColumnDef, type SortingState } from '@tanstack/react-table'
import { AvatarHead } from '../avatars/AvatarHead'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { cn } from '../lib/utils'
import { useLocale, type Locale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import type { OfficeItem } from '../services/panel'
import { formatDateTime, labelOr, RiskChip, SimulationChip, SourceIcon } from './labels'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../components/ui/table'

// The tasks as a list view (FC6b step 2): quick filters, saved views, a sortable table, and the task decided beside it.
const features = tableFeatures({
  rowSortingFeature,
  sortedRowModel: createSortedRowModel(),
  sortFns: { alphanumeric: sortFn_alphanumeric, text: sortFn_text },
})

export type Quick = 'all' | 'mine' | 'department' | 'late' | 'today' | 'approval'
const QUICK: Quick[] = ['all', 'mine', 'department', 'late', 'today', 'approval']
export type SavedView = { name: string; quick: Quick; search: string; sorting: SortingState }
const VIEWS_KEY = 'andar42.tasks.views'
const DEFAULT_SORTING: SortingState = [{ id: 'due', desc: false }]

function isToday(iso: string): boolean {
  const due = new Date(iso)
  const now = new Date()
  return due.getFullYear() === now.getFullYear() && due.getMonth() === now.getMonth() && due.getDate() === now.getDate()
}

/** The quick filters; "Minhas" and "Do departamento" (roadmap EV2) read who has each task. */
const quickTests = (userId: number | null): Record<Quick, (item: OfficeItem) => boolean> => ({
  all: () => true,
  mine: item => item.assignee_user_id !== null && item.assignee_user_id === userId,
  department: item => item.assignee_user_id === null,
  late: item => item.risk === 'late',
  today: item => isToday(item.due_at),
  approval: item => item.approval,
})

function matches(item: OfficeItem, search: string): boolean {
  if (!search) return true
  const text = [item.title, item.entry?.subject, item.case?.code, item.case?.reference, item.desk_title].filter(Boolean).join(' ')
  return text.toLocaleLowerCase().includes(search.toLocaleLowerCase())
}

function readViews(): SavedView[] {
  try {
    const parsed = JSON.parse(window.localStorage.getItem(VIEWS_KEY) ?? '[]') as SavedView[]
    return Array.isArray(parsed) ? parsed.filter(v => typeof v.name === 'string' && QUICK.includes(v.quick)) : []
  } catch {
    return []
  }
}

const functionLabel = (locale: Locale, role: string) =>
  labelOr(locale, `panel.function.${role}`, labelOr(locale, `admin.role.${role}`, role))

function columns(locale: Locale, selected: number | null, onSelect: (id: number) => void): ColumnDef<typeof features, OfficeItem>[] {
  return [
    { id: 'task', accessorFn: item => item.title, sortFn: 'text', header: () => message(locale, 'panel.list.col.task'),
      cell: ({ row }) => {
        const item = row.original
        return <button type="button" aria-pressed={item.id === selected} onClick={() => onSelect(item.id)}
          className="flex flex-col items-start gap-0.5 text-left outline-none focus-visible:ring-2 focus-visible:ring-focus rounded-control">
          <span className="font-bold text-navy hover:text-accent">{item.title}</span>
          {item.entry && <span className="flex max-w-72 items-center gap-1 text-xs text-ink-muted"><SourceIcon source={item.entry.source} /><span className="truncate">{item.entry.subject}</span></span>}
        </button>
      } },
    { id: 'case', accessorFn: item => item.case?.code ?? '', sortFn: 'alphanumeric', header: () => message(locale, 'panel.list.col.case'),
      cell: ({ row }) => row.original.case
        ? <span className="flex flex-col"><a href={`/cases/${row.original.case.id}`} className="font-mono text-xs font-bold text-accent hover:underline">{row.original.case.code}</a>
          {row.original.case.reference && <span className="text-xs whitespace-nowrap text-ink-muted">{row.original.case.reference}</span>}</span>
        : <span className="text-xs text-ink-muted">{message(locale, 'panel.list.noCase')}</span> },
    { id: 'desk', accessorFn: item => item.desk_title ?? '', sortFn: 'text', header: () => message(locale, 'panel.list.col.desk') },
    { id: 'function', accessorFn: item => functionLabel(locale, item.role), sortFn: 'text', header: () => message(locale, 'panel.list.col.function') },
    { id: 'assignee', accessorFn: item => item.assignee?.name ?? '', sortFn: 'text', header: () => message(locale, 'panel.list.col.assignee'),
      cell: ({ row }) => row.original.assignee
        ? <span className="flex items-center gap-1.5 whitespace-nowrap text-sm font-semibold"><AvatarHead avatar={row.original.assignee.avatar} size={22} />{row.original.assignee.name}</span>
        : <Badge variant="outline">{message(locale, 'panel.list.inQueue')}</Badge> },
    { id: 'due', accessorFn: item => item.due_at, sortFn: 'alphanumeric', header: () => message(locale, 'panel.list.col.due'),
      cell: ({ row }) => <span className="whitespace-nowrap text-sm">{formatDateTime(locale, row.original.due_at)}</span> },
    { id: 'status', accessorFn: item => item.risk, enableSorting: false, header: () => message(locale, 'panel.list.col.status'),
      cell: ({ row }) => <span className="flex flex-wrap gap-1">
        {row.original.approval ? <Badge className="bg-sky text-accent-secondary">{message(locale, 'panel.list.approval')}</Badge>
          : <RiskChip risk={row.original.risk} locale={locale} />}
        {row.original.simulation && <SimulationChip locale={locale} />}
      </span> },
  ]
}

/** The person's open tasks as a table, filtered and sorted, with views they can save in this browser. */
export default function TaskList({ items, selected, onSelect, userId = null }:
  { items: OfficeItem[]; selected: number | null; onSelect: (id: number) => void; userId?: number | null }) {
  const { locale } = useLocale()
  const tests = useMemo(() => quickTests(userId), [userId])
  const [quick, setQuick] = useState<Quick>('all')
  const [search, setSearch] = useState('')
  const [views, setViews] = useState<SavedView[]>(readViews)
  const [naming, setNaming] = useState<string | null>(null)
  const shown = useMemo(() => items.filter(item => tests[quick](item) && matches(item, search)), [items, quick, search, tests])
  const columnDefs = useMemo(() => columns(locale, selected, onSelect), [locale, selected, onSelect])
  const table = useTable({ features, columns: columnDefs, data: shown, initialState: { sorting: DEFAULT_SORTING } })

  function storeViews(next: SavedView[]) {
    setViews(next)
    window.localStorage.setItem(VIEWS_KEY, JSON.stringify(next))
  }

  function saveView() {
    const name = naming?.trim()
    if (!name) return
    storeViews([...views.filter(v => v.name !== name), { name, quick, search, sorting: table.state.sorting }])
    setNaming(null)
  }

  function applyView(view: SavedView) {
    setQuick(view.quick)
    setSearch(view.search)
    table.setSorting(view.sorting)
  }

  const counts = Object.fromEntries(QUICK.map(q => [q, items.filter(tests[q]).length])) as Record<Quick, number>
  return <div className="flex flex-col gap-4">
    <div className="flex flex-wrap items-center gap-3">
      <div role="group" aria-label={message(locale, 'panel.list.quick')} className="flex flex-wrap gap-2">
        {QUICK.map(q => <button key={q} type="button" aria-pressed={quick === q} onClick={() => setQuick(q)}
          className="flex items-center gap-1.5 rounded-full border border-line px-3 py-1 text-sm font-bold text-ink-muted outline-none hover:border-accent focus-visible:ring-2 focus-visible:ring-focus aria-pressed:border-accent aria-pressed:bg-mint-soft aria-pressed:text-accent">
          {message(locale, `panel.list.quick.${q}` as MessageKey)}<span className="text-xs">{counts[q]}</span></button>)}
      </div>
      <label className="relative ml-auto flex items-center">
        <span className="sr-only">{message(locale, 'panel.list.search')}</span>
        <Search size={14} aria-hidden="true" className="absolute left-2.5 text-ink-muted" />
        <Input type="search" value={search} onChange={event => setSearch(event.target.value)}
          placeholder={message(locale, 'panel.list.search')} className="w-56 pl-8" />
      </label>
    </div>
    {(views.length > 0 || naming !== null) && <div className="flex flex-wrap items-center gap-2">
      {views.length > 0 && <span className="text-xs font-extrabold tracking-widest text-ink-muted uppercase">{message(locale, 'panel.list.views')}</span>}
      {views.map(view => <span key={view.name} className="flex items-center rounded-full border border-line">
        <button type="button" onClick={() => applyView(view)} className="flex items-center gap-1 rounded-l-full py-1 pr-1 pl-3 text-sm font-bold text-navy outline-none hover:text-accent focus-visible:ring-2 focus-visible:ring-focus">
          <Bookmark size={12} aria-hidden="true" />{view.name}</button>
        <button type="button" aria-label={message(locale, 'panel.list.removeView', { name: view.name })}
          onClick={() => storeViews(views.filter(v => v.name !== view.name))}
          className="rounded-r-full px-2 py-1 text-ink-muted outline-none hover:text-danger focus-visible:ring-2 focus-visible:ring-focus"><X size={12} aria-hidden="true" /></button>
      </span>)}
    </div>}
    <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-ink-muted">
      <span aria-live="polite">{message(locale, 'panel.list.count', { shown: shown.length, total: items.length })}</span>
      {naming === null
        ? <Button variant="ghost" size="sm" onClick={() => setNaming('')}><Bookmark size={14} aria-hidden="true" />{message(locale, 'panel.list.saveView')}</Button>
        : <form className="flex items-center gap-2" onSubmit={event => { event.preventDefault(); saveView() }}>
          <Input autoFocus aria-label={message(locale, 'panel.list.viewName')} placeholder={message(locale, 'panel.list.viewName')}
            value={naming} onChange={event => setNaming(event.target.value)} maxLength={40} className="w-48" />
          <Button type="submit" size="sm" disabled={!naming.trim()}>{message(locale, 'panel.list.save')}</Button>
          <Button type="button" variant="ghost" size="sm" onClick={() => setNaming(null)}>{message(locale, 'shared.dialog.cancel')}</Button>
        </form>}
    </div>
    <Table aria-label={message(locale, 'panel.queue.label')}>
      <TableHeader>
        {table.getHeaderGroups().map(group => <TableRow key={group.id}>
          {group.headers.map(header => {
            const sorted = header.column.getIsSorted()
            const Icon = sorted === 'asc' ? ArrowUp : sorted === 'desc' ? ArrowDown : ArrowUpDown
            return <TableHead key={header.id} scope="col"
              aria-sort={sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : undefined}>
              {header.column.getCanSort()
                ? <button type="button" onClick={header.column.getToggleSortingHandler()} className="flex items-center gap-1 outline-none focus-visible:ring-2 focus-visible:ring-focus rounded-control">
                  <table.FlexRender header={header} /><Icon size={12} aria-hidden="true" className={cn(!sorted && 'opacity-40')} /></button>
                : <table.FlexRender header={header} />}
            </TableHead>
          })}
        </TableRow>)}
      </TableHeader>
      <TableBody>
        {table.getRowModel().rows.map(row => <TableRow key={row.id}
          className={cn('align-top', row.original.id === selected ? 'bg-peach/60' : 'bg-surface hover:bg-surface-raised')}>
          {row.getAllCells().map(cell => <TableCell key={cell.id}><table.FlexRender cell={cell} /></TableCell>)}
        </TableRow>)}
        {shown.length === 0 && <TableRow><TableCell colSpan={7} className="px-3 py-6 text-center text-ink-muted">
          {message(locale, items.length === 0 ? 'panel.queue.empty' : 'panel.list.noMatch')}</TableCell></TableRow>}
      </TableBody>
    </Table>
  </div>
}
