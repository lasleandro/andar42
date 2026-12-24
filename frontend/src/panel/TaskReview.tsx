import { Button } from '../components/ui/button'
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { ExternalLink, FolderOpen, Hand, Link2, Search } from 'lucide-react'
import { AvatarHead } from '../avatars/AvatarHead'
import { useSession } from '../auth/SessionContext'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { newIdempotencyKey } from '../services/api'
import { assignTask, chooseCase, decideTask, getTask, searchCases, type CaseSummary, type Party, type TaskDetail } from '../services/panel'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'
import { DeadlineEditor, DeadlineList } from './Deadlines'
import DraftPanel from './DraftPanel'
import ObjectReview from './ObjectReview'
import { TaskMilestones } from './Milestones'
import { formatDateTime, labelOr, RiskChip, SimulationChip, SourceIcon } from './labels'
import { Input } from '../components/ui/input'
import { Badge } from '../components/ui/badge'
import { wordOr } from '../words/words'
import { useWords } from '../words/WordsContext'

/** The decision that says an entry is about a case already open: it needs the case chosen first. */
const EXISTING = 'existing'
const PANEL_ERRORS = ['TASK_STALE', 'TASK_NOT_OPEN', 'TASK_SEPARATION_OF_DUTIES', 'TASK_ASSIGNED_TO_OTHER', 'CONFLICT', 'POLICY_FORBIDS'] as const

function useErrorText() {
  const { locale } = useLocale()
  return (code: string) => (PANEL_ERRORS as readonly string[]).includes(code)
    ? message(locale, `panel.error.${code as typeof PANEL_ERRORS[number]}`) : message(locale, 'panel.error.generic')
}

function Entry({ task }: { task: TaskDetail }) {
  const { locale } = useLocale()
  const entry = task.entry
  if (!entry) return null
  const fields = Object.entries(entry.fields).filter(([, value]) => value)
  return <section aria-labelledby="entry-title" className="flex flex-col gap-3 rounded-control bg-surface-raised p-4">
    <h3 id="entry-title" className="flex items-center gap-2 font-bold text-ink">
      <SourceIcon source={entry.source} />{message(locale, 'panel.entry.title')}: {message(locale, `panel.source.${entry.source}`)}
    </h3>
    <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
      {entry.sender && <><dt className="text-ink-muted">{message(locale, 'panel.entry.from')}</dt><dd>{entry.sender}</dd></>}
      <dt className="text-ink-muted">{message(locale, 'panel.entry.received')}</dt><dd>{formatDateTime(locale, entry.received_at)}</dd>
      {fields.map(([name, value]) => <div key={name} className="contents">
        <dt className="text-ink-muted">{labelOr(locale, `panel.entry.field.${name}`, name)}</dt><dd>{value}</dd>
      </div>)}
      {entry.case && <><dt className="text-ink-muted">{message(locale, 'panel.entry.case')}</dt>
        <dd><a className="font-semibold text-accent underline" href={`/cases/${entry.case.id}`}>{entry.case.code}</a></dd></>}
    </dl>
    {entry.subject && <p className="font-semibold text-ink">{entry.subject}</p>}
    {entry.text && <div>
      <p className="text-xs font-semibold text-ink-muted">{message(locale, 'panel.entry.text')}</p>
      <pre className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap rounded-control bg-surface p-3 font-sans text-sm">{entry.text}</pre>
    </div>}
    <div>
      <p className="text-xs font-semibold text-ink-muted">{message(locale, 'panel.entry.documents')}</p>
      {entry.documents.length === 0 ? <p className="text-sm text-ink-muted">{message(locale, 'panel.entry.noDocuments')}</p> :
        <ul className="mt-1 flex flex-wrap gap-2">{entry.documents.map(doc => <li key={doc.id}>
          {doc.url ? <Button asChild variant="outline"><a href={doc.url} target="_blank" rel="noopener noreferrer"
            aria-label={message(locale, 'panel.entry.openDocument', { name: doc.filename })}>
            <ExternalLink size={14} aria-hidden="true" />{doc.filename}</a></Button>
            : <Badge variant="outline">{doc.filename}</Badge>}
        </li>)}</ul>}
    </div>
  </section>
}

function parties(list: Party[]): string {
  return list.map(party => party.document ? `${party.name} (${party.document})` : party.name).join(', ')
}

/** Cases the entry may be about, and a search for others; the person links the entry to one of them. */
function CaseChooser({ task, onChosen }: { task: TaskDetail; onChosen: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const errorText = useErrorText()
  const [search, setSearch] = useState('')
  const [found, setFound] = useState<CaseSummary[] | null>(null)

  async function find(event: FormEvent) {
    event.preventDefault()
    if (search.trim()) setFound(await searchCases(search.trim()).catch(() => []))
  }

  async function choose(item: CaseSummary) {
    const outcome = await chooseCase(task.id, item.id, newIdempotencyKey())
    if (!outcome.ok) return toast.error(errorText(outcome.code))
    toast.success({ key: 'panel.candidates.chosen', args: { code: item.code } })
    onChosen()
  }

  const candidates: (CaseSummary & { parties?: Party[] })[] = found ?? task.candidates ?? []
  return <section aria-labelledby="candidates-title" className="flex flex-col gap-3">
    <h3 id="candidates-title" className="font-bold text-ink">{message(locale, 'panel.candidates.title')}</h3>
    <form className="flex items-end gap-2" onSubmit={event => void find(event)}>
      <Field label={message(locale, 'panel.candidates.search')}>
        <Input maxLength={100} value={search} onChange={event => setSearch(event.target.value)} />
      </Field>
      <Button type="submit" variant="outline" aria-label={message(locale, 'panel.candidates.search')}><Search size={16} aria-hidden="true" /></Button>
    </form>
    {candidates.length === 0 ? <p className="text-sm text-ink-muted">{message(locale, 'panel.candidates.empty')}</p> :
      <ul className="flex flex-col gap-2">{candidates.map(item => <li key={item.id}
        className="flex flex-wrap items-center justify-between gap-2 rounded-control border border-line p-3">
        <div className="min-w-0">
          <p className="font-semibold text-ink">{item.code} <span className="font-normal text-ink-muted">{item.reference}</span></p>
          <p className="text-sm text-ink-muted">{item.parties ? parties(item.parties) : item.title}</p>
        </div>
        <Button type="button" variant="outline" aria-label={message(locale, 'panel.candidates.chooseCase', { code: item.code })}
          onClick={() => void choose(item)}><Link2 size={16} aria-hidden="true" />{message(locale, 'panel.candidates.choose')}</Button>
      </li>)}</ul>}
  </section>
}

/** Who has the task (roadmap EV2): its person and why, or the department's queue with "Assumir". */
function Assignee({ task, onTaken }: { task: TaskDetail; onTaken: () => void }) {
  const { locale } = useLocale()
  const { session } = useSession()
  const toast = useToast()
  const errorText = useErrorText()
  if (task.assignee) return <p className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
    <AvatarHead avatar={task.assignee.avatar} size={24} />
    <strong className="text-ink">{message(locale, 'panel.assign.with', { name: task.assignee.name })}</strong>
    {task.assignment_reason && <span>({message(locale, `panel.assign.reason.${task.assignment_reason}`)})</span>}
  </p>
  if (task.status !== 'open' || !session) return null

  async function take() {
    const outcome = await assignTask(task.id, session!.user.id)
    if (outcome.ok) return onTaken()
    toast.error(outcome.code === 'TASK_ALREADY_ASSIGNED' ? message(locale, 'panel.assign.alreadyTaken') : errorText(outcome.code))
    onTaken()
  }

  return <p className="flex flex-wrap items-center gap-3 text-sm text-ink-muted">
    {message(locale, 'panel.assign.unassigned')}
    <Button type="button" variant="outline" size="sm" onClick={() => void take()}><Hand size={14} aria-hidden="true" />{message(locale, 'panel.assign.take')}</Button>
  </p>
}

/** A task with the entry it is about, and its decisions. A decision on a task that changed meanwhile reloads it. */
export default function TaskReview({ taskId, onDecided }: { taskId: number; onDecided: () => void }) {
  const { locale } = useLocale()
  const words = useWords()
  const toast = useToast()
  const errorText = useErrorText()
  const [task, setTask] = useState<TaskDetail | null | 'failed'>(null)
  const [busy, setBusy] = useState(false)
  const decisionKey = useRef(newIdempotencyKey())

  const load = useCallback(() => { getTask(taskId).then(setTask, () => setTask('failed')) }, [taskId])
  useEffect(() => { setTask(null); decisionKey.current = newIdempotencyKey(); load() }, [load])

  if (task === null) return null
  if (task === 'failed') return <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>

  async function decide(decision: string) {
    if (task === null || task === 'failed') return
    setBusy(true)
    const outcome = await decideTask(task.id, decision, task.bound_digest, decisionKey.current)
    setBusy(false)
    if (outcome.ok || outcome.code !== 'NETWORK') decisionKey.current = newIdempotencyKey()
    if (outcome.ok) {
      toast.success({ key: 'panel.decided' })
      return onDecided()
    }
    toast.error(errorText(outcome.code))
    if (outcome.code === 'TASK_STALE') load()
    if (outcome.code === 'TASK_NOT_OPEN') onDecided()
  }

  const needsCase = task.decisions.includes(EXISTING) && !task.entry?.case
  const link = task.entry?.proposed_link
  return <article aria-labelledby="task-title" className="flex flex-col gap-5">
    <header className="flex flex-col gap-2">
      <h2 id="task-title" className="text-2xl font-extrabold tracking-tight text-ink">{task.title}</h2>
      <div className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
        <RiskChip risk={task.risk} locale={locale} />
        <span>{message(locale, 'panel.queue.due', { date: formatDateTime(locale, task.due_at) })}</span>
        {task.simulation && <SimulationChip locale={locale} />}
      </div>
      <Assignee task={task} onTaken={load} />
    </header>
    <Entry task={task} />
    {link && <p className="flex items-center gap-2 rounded-control border border-line p-3 text-sm">
      <FolderOpen size={16} aria-hidden="true" className="text-accent" />
      <strong>{message(locale, 'panel.link.title')}:</strong> {labelOr(locale, `panel.link.${link}`, link)}
    </p>}
    {needsCase && <CaseChooser task={task} onChosen={load} />}
    {task.status === 'open' && task.deadlines?.some(item => item.status === 'proposed')
      ? <DeadlineEditor key={task.deadlines.map(item => item.id).join()} task={task} onSaved={load} />
      : task.deadlines && task.deadlines.length > 0 && <DeadlineList deadlines={task.deadlines} />}
    <TaskMilestones taskId={task.id} />
    <ObjectReview task={task} />
    <DraftPanel task={task} onSaved={load} />
    {task.status === 'open' && !task.mine && task.assignee && <p className="rounded-control border border-line bg-surface-raised p-3 text-sm text-ink-muted">
      {message(locale, 'panel.assign.otherPerson', { name: task.assignee.name })}</p>}
    {task.status === 'open' && task.mine && <section aria-labelledby="decide-title" className="flex flex-col gap-2">
      <h3 id="decide-title" className="font-bold text-ink">{message(locale, 'panel.decide.title')}</h3>
      {needsCase && <p className="text-sm text-ink-muted">{message(locale, 'panel.decide.needsCase')}</p>}
      <div className="flex flex-wrap gap-2">{task.decisions.map(decision =>
        <Button key={decision} type="button" disabled={busy || (decision === EXISTING && needsCase)}
          onClick={() => void decide(decision)}>{wordOr(words, 'decisions', decision)}</Button>)}
      </div>
    </section>}
  </article>
}
