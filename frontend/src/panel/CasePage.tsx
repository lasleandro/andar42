import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { ArrowLeft, ArrowRight, Check, CircleDot, ExternalLink, FolderOpen, Hourglass, TriangleAlert } from 'lucide-react'
import { AvatarHead } from '../avatars/AvatarHead'
import { Badge, badgeVariants } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { DRIVE_FOLDER_URL, getCase, getCaseEvents, type CasePage as CaseData, type OfficeEvent, type PathDesk } from '../services/panel'
import { DeadlineList } from './Deadlines'
import { DraftSummary } from './DraftPanel'
import ActorNetwork from './ActorNetwork'
import { CaseHandoffs } from './NetworkView'
import Sends from './Sends'
import { formatDateTime, labelOr, RiskChip, SimulationChip, SourceIcon } from './labels'
import { EventList } from './EventFeed'
import AssignControl from './AssignControl'
import { MilestoneList } from './Milestones'
import { draftNoun, functionWord, titled } from '../words/words'
import { useWords } from '../words/WordsContext'

const RECENT = 6

type CaseEvents = { events: OfficeEvent[]; next: number | null } | 'failed' | null

/** The case's history (roadmap EV5): the same events and sentences as the Eventos view, its entries' arrival included. */
function CaseHistory({ history, onMore }: { history: CaseEvents; onMore: () => void }) {
  const { locale } = useLocale()
  if (history === null) return <div aria-busy="true" className="min-h-24" />
  if (history === 'failed') return <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>
  if (history.events.length === 0) return <p className="text-ink-muted">{message(locale, 'panel.events.empty')}</p>
  return <div className="flex flex-col gap-3">
    <EventList events={history.events} showCase={false} headingLevel="h3" />
    {history.next !== null && <Button variant="ghost" className="w-fit self-center" onClick={onMore}>{message(locale, 'panel.events.more')}</Button>}
  </div>
}

const STAGE: Record<PathDesk['state'], { Icon: typeof Check; className: string }> = {
  done: { Icon: Check, className: 'border-accent bg-mint-soft text-accent' },
  current: { Icon: CircleDot, className: 'border-warning bg-peach text-warning ring-2 ring-warning/30' },
  stopped: { Icon: TriangleAlert, className: 'border-danger bg-surface text-danger' },
  ahead: { Icon: Hourglass, className: 'border-line bg-surface text-ink-muted' },
}

/** The desks in order, each marked as passed, current, stopped or ahead: the case's way through the office. */
function StagePath({ path }: { path: PathDesk[] }) {
  const { locale } = useLocale()
  return <ol aria-label={message(locale, 'panel.case.path')} className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
    {path.map(desk => {
      const { Icon, className } = STAGE[desk.state]
      return <li key={desk.key} aria-current={desk.state === 'current' ? 'step' : undefined}
        className={cn('flex flex-col gap-0.5 rounded-control border px-3 py-2', className)}>
        <span className="flex items-center gap-1.5 text-sm font-bold"><Icon size={14} aria-hidden="true" />{desk.title}</span>
        <span className="text-xs">{message(locale, `panel.case.stage.${desk.state}`)}</span>
      </li>
    })}
  </ol>
}

function Highlight({ label, children }: { label: string; children: ReactNode }) {
  return <div className="flex min-w-0 flex-col gap-0.5">
    <span className="text-xs font-extrabold tracking-widest text-ink-muted uppercase">{label}</span>
    <span className="font-bold text-navy">{children}</span>
  </div>
}

/** The first open task of the case, where it waits and who can decide it, with a way to open it. */
function NextStepBanner({ step, canAssign, onAssigned }: { step: CaseData['next'][number]; canAssign: boolean; onAssigned: () => void }) {
  const { locale } = useLocale()
  const words = useWords()
  return <div className="flex flex-wrap items-center gap-4 rounded-control border border-warning/40 bg-peach/60 p-4">
    <div className="flex min-w-0 flex-1 flex-col gap-1">
      <strong className="text-navy">{message(locale, 'panel.case.nextStep', { task: step.title, desk: step.desk_title ?? '' })}</strong>
      <span className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
        {message(locale, 'panel.case.whoActs')}
        {step.assignee ? <span className="flex items-center gap-1 font-bold text-ink">
          <AvatarHead avatar={step.assignee.avatar} size={22} />{step.assignee.name}
          {step.assignment_reason && <span className="font-normal text-ink-muted">({message(locale, `panel.assign.reason.${step.assignment_reason}`)})</span>}
        </span> : <>
          {step.people.length === 0 && <span>{functionWord(locale, words, step.role)}</span>}
          {step.people.map(person => <span key={person.user_id} className="flex items-center gap-1 font-bold text-ink">
            <AvatarHead avatar={person.avatar} size={22} />{person.name}</span>)}
          <span>· {message(locale, 'panel.assign.unassigned')}</span>
        </>}
      </span>
      {canAssign && <AssignControl taskId={step.task_id} assigneeId={step.assignee?.user_id ?? null} onAssigned={onAssigned} />}
    </div>
    <RiskChip risk={step.risk} locale={locale} />
    <Button asChild><a href={`/panel?task=${step.task_id}`}>{message(locale, 'panel.case.openTask')}<ArrowRight size={16} aria-hidden="true" /></a></Button>
  </div>
}

/** A case (FC6b step 3): highlights, its way through the desks, the next step with who acts, tabs and recent activity. */
export default function CasePage({ caseId }: { caseId: number }) {
  const { locale } = useLocale()
  const words = useWords()
  const [data, setData] = useState<CaseData | null | 'failed'>(null)
  const [history, setHistory] = useState<CaseEvents>(null)

  const load = useCallback(() => {
    getCase(caseId, locale).then(setData, () => setData('failed'))
    getCaseEvents(caseId, { locale }).then(page => setHistory({ events: page.data, next: page.next_cursor }), () => setHistory('failed'))
  }, [caseId, locale])
  useEffect(() => { load() }, [load])

  function loadEarlier() {
    if (!history || history === 'failed' || history.next === null) return
    getCaseEvents(caseId, { locale, before: history.next }).then(
      page => setHistory({ events: [...history.events, ...page.data], next: page.next_cursor }), () => setHistory('failed'))
  }

  const back = <Button asChild variant="ghost" className="w-fit"><a href="/panel"><ArrowLeft size={16} aria-hidden="true" />{message(locale, 'panel.case.back')}</a></Button>
  if (data === null) return null
  if (data === 'failed') return <section className="flex flex-col gap-4">{back}
    <p role="alert" className="text-ink-muted">{message(locale, 'panel.case.notFound')}</p></section>

  const nextDeadline = data.deadlines.filter(d => d.status === 'active' && d.due_at).sort((a, b) => a.due_at!.localeCompare(b.due_at!))[0]
  const documents = data.entries.flatMap(entry => entry.documents)
  const where = data.path.filter(d => d.state === 'current' || d.state === 'stopped').map(d => d.title)

  return <section className="flex flex-col gap-6">
    {back}
    <Card className="gap-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          {data.reference && <p className="text-sm font-bold text-accent">{message(locale, 'panel.case.reference')}: {data.reference}</p>}
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{data.code}</h1>
          <p className="mt-1 text-lg text-ink">{data.title}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline">{labelOr(locale, `panel.case.status.${data.status}`, data.status)}</Badge>
          {data.simulated && <SimulationChip locale={locale} />}
          {data.folder_id && !data.simulated && <Button asChild variant="outline">
            <a href={`${DRIVE_FOLDER_URL}${data.folder_id}`} target="_blank" rel="noopener noreferrer">
              <FolderOpen size={16} aria-hidden="true" />{message(locale, 'panel.case.folder')}</a></Button>}
        </div>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Highlight label={message(locale, 'panel.case.parties')}>{data.parties.map(p => p.name).join(', ') || '-'}</Highlight>
        <Highlight label={message(locale, 'panel.case.opened')}>{data.opened_at ? formatDateTime(locale, data.opened_at) : '-'}</Highlight>
        <Highlight label={message(locale, 'panel.case.nextDeadline')}>{nextDeadline
          ? `${labelOr(locale, `panel.deadlines.kind.${nextDeadline.kind}`, nextDeadline.kind)} · ${formatDateTime(locale, nextDeadline.due_at!)}` : '-'}</Highlight>
        <Highlight label={message(locale, 'panel.case.where')}>{where.join(', ') || message(locale, 'panel.case.nowhere')}</Highlight>
      </div>
      <MilestoneList milestones={data.milestones ?? []} />
      {data.path.length > 0 && <StagePath path={data.path} />}
      {data.next[0] && <NextStepBanner step={data.next[0]} canAssign={data.can_assign} onAssigned={load} />}
    </Card>
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <Card className="min-w-0">
        <Tabs defaultValue="draft">
          <TabsList aria-label={message(locale, 'panel.case.tabs')}>
            <TabsTrigger value="draft">{titled(draftNoun(locale, words, data.project_id))}</TabsTrigger>
            <TabsTrigger value="details">{message(locale, 'panel.case.details')}</TabsTrigger>
            <TabsTrigger value="deadlines">{message(locale, 'panel.deadlines.title')} ({data.deadlines.length})</TabsTrigger>
            <TabsTrigger value="documents">{message(locale, 'panel.case.documents')} ({documents.length})</TabsTrigger>
            <TabsTrigger value="network">{message(locale, 'panel.network.tab')}</TabsTrigger>
            <TabsTrigger value="trail">{message(locale, 'panel.case.timeline')}</TabsTrigger>
          </TabsList>
          <TabsContent value="draft" className="flex flex-col gap-4">
            {data.drafts.length === 0 && <p className="text-ink-muted">{message(locale, 'panel.case.noDraft', { noun: draftNoun(locale, words, data.project_id) })}</p>}
            {data.drafts.map(draft => <DraftSummary key={draft.id} draft={draft} />)}
            <Sends sends={data.sends} />
          </TabsContent>
          <TabsContent value="details" className="grid gap-6 md:grid-cols-2">
            <section aria-labelledby="parties-title">
              <h2 id="parties-title" className="font-bold text-navy">{message(locale, 'panel.case.parties')}</h2>
              <ul className="mt-2 flex flex-col gap-1 text-sm">{data.parties.map(party =>
                <li key={`${party.name}-${party.document}`}>{party.name}{party.document && <span className="text-ink-muted"> ({party.document})</span>}</li>)}
              </ul>
            </section>
            <section aria-labelledby="entries-title">
              <h2 id="entries-title" className="font-bold text-navy">{message(locale, 'panel.case.entries')}</h2>
              <ul className="mt-2 flex flex-col gap-3 text-sm">{data.entries.map(entry => <li key={entry.id}>
                <p className="flex items-center gap-1 font-semibold"><SourceIcon source={entry.source} />{entry.subject}</p>
                <p className="text-ink-muted">{formatDateTime(locale, entry.received_at)}</p>
              </li>)}</ul>
            </section>
          </TabsContent>
          <TabsContent value="deadlines">
            {data.deadlines.length === 0 ? <p className="text-ink-muted">{message(locale, 'panel.case.noDeadlines')}</p>
              : <DeadlineList deadlines={data.deadlines} />}
          </TabsContent>
          <TabsContent value="documents">
            {documents.length === 0 && <p className="text-ink-muted">{message(locale, 'panel.case.noDocuments')}</p>}
            <ul className="flex flex-wrap gap-2">{documents.map(doc => <li key={doc.id}>
              {doc.url ? <a className={badgeVariants({ variant: 'link' })} href={doc.url} target="_blank" rel="noopener noreferrer"
                aria-label={message(locale, 'panel.entry.openDocument', { name: doc.filename })}>
                <ExternalLink size={12} aria-hidden="true" />{doc.filename}</a>
                : <Badge variant="outline">{doc.filename}</Badge>}
            </li>)}</ul>
          </TabsContent>
          <TabsContent value="network" className="flex flex-col gap-6">
            <ActorNetwork projectId={data.project_id} caseId={data.id} />
            <CaseHandoffs handoffs={data.handoffs} path={data.path} />
          </TabsContent>
          <TabsContent value="trail"><CaseHistory history={history} onMore={loadEarlier} /></TabsContent>
        </Tabs>
      </Card>
      <aside>
        <Card className="gap-3 p-5">
          <h2 className="font-bold text-navy">{message(locale, 'panel.case.activity')}</h2>
          {history && history !== 'failed' && history.events.length > 0
            && <EventList events={history.events.slice(0, RECENT)} showCase={false} headingLevel="h3" />}
          {history && (history === 'failed' || history.events.length === 0)
            && <p className="text-sm text-ink-muted">{message(locale, history === 'failed' ? 'panel.loadFailed' : 'panel.events.empty')}</p>}
        </Card>
      </aside>
    </div>
  </section>
}
