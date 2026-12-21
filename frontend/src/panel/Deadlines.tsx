import { Button } from '../components/ui/button'
import { useState, type FormEvent } from 'react'
import { CalendarClock, Save } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { setDeadlines, type Deadline, type TaskDetail } from '../services/panel'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'
import { formatDateTime, labelOr } from './labels'
import { Input } from '../components/ui/input'
import { Badge } from '../components/ui/badge'

/** `YYYY-MM-DDTHH:mm` in the browser's time zone, for a datetime-local input. */
function localInput(iso: string | null): string {
  if (!iso) return ''
  const date = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function useKindLabel() {
  const { locale } = useLocale()
  return (kind: string) => labelOr(locale, `panel.deadlines.kind.${kind}`, kind)
}

/** A case's deadlines, read only: date, state and revision. */
export function DeadlineList({ deadlines }: { deadlines: Deadline[] }) {
  const { locale } = useLocale()
  const kindLabel = useKindLabel()
  return <ul className="flex flex-col gap-2">{deadlines.map(item => <li key={item.id}
    className={`flex flex-wrap items-center gap-2 text-sm ${item.status === 'superseded' ? 'text-ink-muted line-through' : ''}`}>
    <CalendarClock size={14} aria-hidden="true" />
    <strong>{kindLabel(item.kind)}</strong>
    <span>{item.due_at ? formatDateTime(locale, item.due_at) : item.reason}</span>
    <Badge variant="outline">{labelOr(locale, `panel.deadlines.status.${item.status}`, item.status)}</Badge>
    {item.revision > 1 && <span className="text-xs text-ink-muted">{message(locale, 'panel.deadlines.revision', { revision: item.revision })}</span>}
  </li>)}</ul>
}

type Row = { date: string; notApplicable: boolean; reason: string }

/** The proposals of the task's case, as the person corrects them before confirming. */
export function DeadlineEditor({ task, onSaved }: { task: TaskDetail; onSaved: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const kindLabel = useKindLabel()
  const proposals = (task.deadlines ?? []).filter(item => item.status === 'proposed')
  const [rows, setRows] = useState<Record<string, Row>>(() => Object.fromEntries(proposals.map(item =>
    [item.kind, { date: localInput(item.due_at), notApplicable: false, reason: item.reason ?? '' }])))
  const basis = proposals.find(item => item.basis.term)?.basis

  async function save(event: FormEvent) {
    event.preventDefault()
    const values = Object.entries(rows).filter(([, row]) => row.notApplicable ? row.reason.trim() : row.date)
      .map(([kind, row]) => row.notApplicable ? { kind, not_applicable_reason: row.reason.trim() }
        : { kind, due_at: new Date(row.date).toISOString() })
    const outcome = await setDeadlines(task.id, values)
    if (!outcome.ok) return toast.error({ key: 'panel.error.generic' })
    toast.success({ key: 'panel.deadlines.saved' })
    onSaved()
  }

  const change = (kind: string, patch: Partial<Row>) => setRows(current => ({ ...current, [kind]: { ...current[kind], ...patch } }))
  return <form aria-labelledby="deadlines-title" className="flex flex-col gap-3 rounded-control border border-line p-4"
    onSubmit={event => void save(event)}>
    <h3 id="deadlines-title" className="font-bold text-ink">{message(locale, 'panel.deadlines.title')}</h3>
    {basis?.term ? <p className="text-sm text-ink-muted">{message(locale, 'panel.deadlines.term', { term: basis.term })}</p>
      : <p className="text-sm text-ink-muted">{message(locale, 'panel.deadlines.empty')}</p>}
    {basis?.assumed_unit && <p role="note" className="text-sm text-warning">{message(locale, 'panel.deadlines.assumedUnit')}</p>}
    {Object.entries(rows).map(([kind, row]) => <div key={kind} className="flex flex-wrap items-end gap-3">
      <Field label={message(locale, 'panel.deadlines.date', { kind: kindLabel(kind) })}>
        <Input type="datetime-local" value={row.date} disabled={row.notApplicable}
          onChange={event => change(kind, { date: event.target.value })} />
      </Field>
      <label className="flex items-center gap-2 text-sm text-ink-muted">
        <input type="checkbox" checked={row.notApplicable} onChange={event => change(kind, { notApplicable: event.target.checked })} />
        {message(locale, 'panel.deadlines.notApplicable')}
      </label>
      {row.notApplicable && <Field label={message(locale, 'panel.deadlines.reason', { kind: kindLabel(kind) })}>
        <Input required minLength={3} maxLength={500} value={row.reason}
          onChange={event => change(kind, { reason: event.target.value })} />
      </Field>}
    </div>)}
    <Button type="submit" variant="outline" className="self-start"><Save size={16} aria-hidden="true" />{message(locale, 'panel.deadlines.save')}</Button>
  </form>
}
