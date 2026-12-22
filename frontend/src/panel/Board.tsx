import { useId } from 'react'
import { RobotFace } from '../avatars/AvatarHead'
import { Badge } from '../components/ui/badge'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { Desk, Office, OfficeItem, StalledRun } from '../services/panel'
import { STATES } from './deskStates'
import QueueItem from './QueueItem'

/** In a column, the late first, then by due date. */
const byUrgency = (a: OfficeItem, b: OfficeItem) =>
  Number(b.risk === 'late') - Number(a.risk === 'late') || a.due_at.localeCompare(b.due_at)

type Column = { key: string; title: string; desk: Desk | null; all: OfficeItem[]; shown: OfficeItem[]; stalled: StalledRun[] }

/** The desks as columns in the flow's order, and a last "Sem mesa" column only when some work falls outside every
 *  desk, so nothing read is left off the board. `shown` are the items the toolbar's filter keeps. */
export function boardColumns(office: Office, shown: OfficeItem[]): Column[] {
  const placed = new Set(office.desks.map(desk => desk.key))
  const at = (key: string | null) => (item: { desk: string | null }) => key === null ? !placed.has(item.desk ?? '') : item.desk === key
  const column = (key: string | null, title: string, desk: Desk | null): Column => ({ key: key ?? '', title, desk,
    all: office.items.filter(at(key)), shown: shown.filter(at(key)).sort(byUrgency), stalled: office.stalled.filter(at(key)) })
  const columns = office.desks.map(desk => column(desk.key, desk.title, desk))
  const outside = column(null, '', null)
  return outside.all.length > 0 || outside.stalled.length > 0 ? [...columns, outside] : columns
}

function StalledCard({ run, showHealth }: { run: StalledRun; showHealth: boolean }) {
  const { locale } = useLocale()
  return <div className="flex flex-col gap-1 rounded-control border-2 border-danger bg-surface px-3 py-2.5 text-sm">
    <span className="font-bold text-danger">{message(locale, `panel.office.run.${run.status}`, { run: run.run_id })}</span>
    {showHealth && <span className="flex flex-wrap gap-x-3 gap-y-1">
      <a href={`/flow?run=${run.run_id}`} className="font-bold text-accent hover:underline">{message(locale, 'panel.flow.open')}</a>
      <a href="/project-health" className="font-bold text-accent hover:underline">{message(locale, 'panel.office.health')}</a>
    </span>}
  </div>
}

function ColumnHead({ column, id }: { column: Column; id: string }) {
  const { locale } = useLocale()
  const { desk } = column
  const state = desk ? STATES[desk.state] : null
  const filtered = column.shown.length !== column.all.length
  return <div className="flex flex-col gap-2 border-b border-line px-3 pt-3 pb-2.5">
    <h3 id={id} className="text-base font-extrabold text-navy">{desk ? column.title : message(locale, 'panel.board.unplaced')}</h3>
    {desk && state && <span className="flex flex-wrap items-center gap-2">
      <Badge className={state.badge}><state.Icon aria-hidden="true" />{message(locale, `panel.office.state.${desk.state}`)}</Badge>
      {desk.agent && <span className="flex items-center gap-1.5 text-xs font-bold text-ink">
        <RobotFace kind={desk.agent.kind} size={20} />{desk.agent.name}
        <span className="font-normal text-ink-muted">· {message(locale, `panel.office.agent.${desk.agent.kind}`)}</span></span>}
    </span>}
    <span className="flex flex-wrap gap-x-3 text-xs text-ink-muted">
      <span>{message(locale, 'panel.office.tasks', { count: desk?.tasks ?? column.all.length })}</span>
      {(desk?.late ?? 0) > 0 && <span className="font-bold text-danger">{message(locale, 'panel.office.late', { count: desk!.late })}</span>}
      {column.stalled.length > 0 && <span className="font-bold text-danger">{message(locale, 'panel.office.stalled', { count: column.stalled.length })}</span>}
      {filtered && <span className="font-bold text-accent">{message(locale, 'panel.board.shown', { shown: column.shown.length, total: column.all.length })}</span>}
    </span>
  </div>
}

function BoardColumn({ column, selected, onSelect, showHealth }:
  { column: Column; selected: number | null; onSelect: (id: number) => void; showHealth: boolean }) {
  const { locale } = useLocale()
  const id = useId()
  const edge = column.desk ? STATES[column.desk.state].edge : 'border-l-line'
  const empty = column.all.length === 0 && column.stalled.length === 0
  return <section aria-labelledby={id} className={cn('flex max-h-[75vh] w-72 flex-none flex-col rounded-panel border border-l-[6px] border-line bg-surface-raised', edge)}>
    <ColumnHead column={column} id={id} />
    <ul className="flex min-h-16 flex-col gap-2 overflow-y-auto p-3">
      {column.stalled.map(run => <li key={`run-${run.run_id}`}><StalledCard run={run} showHealth={showHealth} /></li>)}
      {column.shown.map(item => <li key={item.id}>
        <QueueItem task={item} selected={item.id === selected} onSelect={() => onSelect(item.id)} />
      </li>)}
      {empty && <li className="py-2 text-center text-sm font-bold text-success">{message(locale, 'panel.office.state.free')}</li>}
    </ul>
  </section>
}

/** The Quadro (roadmap PU1): the project's work by desk, in the flow's order. A card changes column when the flow
 *  moves its case, never by hand: the board has no drag and drop (§2). Each column is a section named by its desk,
 *  holding a list of card buttons, so the reading order is the flow's, then each column's. */
export default function Board({ office, items, selected, onSelect, showHealth }: {
  office: Office; items: OfficeItem[]; selected: number | null; onSelect: (id: number) => void; showHealth: boolean
}) {
  const { locale } = useLocale()
  return <div className="flex flex-col gap-3">
    <p className="text-sm text-ink-muted">{message(locale, 'panel.board.lead')}</p>
    <div role="region" aria-label={message(locale, 'panel.board.label')} className="-mx-1 overflow-x-auto px-1 pb-2">
      <div className="flex items-start gap-4">
        {boardColumns(office, items).map(column => <BoardColumn key={column.key || 'unplaced'} column={column} selected={selected}
          onSelect={onSelect} showHealth={showHealth} />)}
      </div>
    </div>
  </div>
}
