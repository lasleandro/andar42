import { Cog, Inbox, UserRound } from 'lucide-react'
import { AvatarHead, RobotFace } from '../avatars/AvatarHead'
import { Badge } from '../components/ui/badge'
import { cn } from '../lib/utils'
import type { Locale } from '../localeContext'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { EventActor, OfficeEvent } from '../services/panel'
import { labelOr, SimulationChip } from './labels'

/** The actor as the sentence names them: a member by their name now, an agent, a sender, or the platform. */
function actorName(locale: Locale, actor: EventActor): string {
  if (actor.kind === 'system') return message(locale, 'panel.events.actor.system')
  if (actor.kind === 'agent') return actor.name
  if (actor.kind === 'external') return actor.name ?? message(locale, 'panel.events.actor.unknown')
  return actor.name ?? message(locale, 'panel.events.actor.removed')
}

/** Where a task went: the person, else the department (the station that seats the function). */
function destination(locale: Locale, to: OfficeEvent['to']): string {
  if (to?.person) return to.person.name ?? message(locale, 'panel.events.actor.removed')
  if (to?.label) return to.label
  return to?.role ? labelOr(locale, `panel.function.${to.role}`, to.role) : ''
}

const capitalized = (text: string) => text.charAt(0).toLocaleUpperCase() + text.slice(1)

/** One event in words (roadmap EV4): the template's phrase when it has one ("Rita arquivou o ofício na pasta do
 * caso"), else the platform's sentence for the verb. The API sends the parts; the words are written here. */
export function eventSentence(locale: Locale, event: OfficeEvent): string {
  const actor = actorName(locale, event.actor)
  const task = event.task_title ?? ''
  const to = destination(locale, event.to)
  const sentence = (): string => {
    if (event.phrase) return message(locale, 'panel.events.sentence.phrase', { actor, phrase: event.phrase })
    switch (event.verb) {
      case 'received':
        return message(locale, 'panel.events.sentence.received', { term: event.term ?? message(locale, 'panel.events.object.entry'), actor })
      case 'routed': return message(locale, 'panel.events.sentence.routed', { actor, task, to })
      case 'assigned': return event.actor.kind === 'member'
        ? message(locale, 'panel.events.sentence.assignedBy', { actor, task, to })
        : message(locale, 'panel.events.sentence.assigned', { task, to, reason: labelOr(locale, `panel.assign.reason.${event.outcome}`, event.outcome ?? '') })
      case 'taken': return message(locale, 'panel.events.sentence.taken', { actor, task })
      case 'reassigned': return event.to?.person
        ? message(locale, 'panel.events.sentence.reassigned', { actor, task, to })
        : message(locale, 'panel.events.sentence.released', { task, to })
      case 'decided': return message(locale, 'panel.events.sentence.decided',
        { actor, task, decision: labelOr(locale, `panel.decision.${event.outcome}`, event.outcome ?? '') })
      case 'escalated': return message(locale, 'panel.events.sentence.escalated', { actor, to })
      case 'expired': case 'paused': case 'resumed': case 'failed': case 'completed':
        return message(locale, `panel.events.sentence.${event.verb}`)
      default: return message(locale, 'panel.events.sentence.generic', {
        actor, verb: labelOr(locale, `panel.events.verb.${event.verb}`, event.verb),
        object: event.term ?? labelOr(locale, `panel.events.object.${event.object_type}`, event.object_type) })
    }
  }
  return capitalized(sentence())
}

/** The actor's face: the member's character, the agent's robot, an inbox for a sender, a cog for the platform. */
function ActorFace({ actor }: { actor: EventActor }) {
  const round = 'flex size-9 flex-none items-center justify-center rounded-full'
  if (actor.kind === 'agent') return <span className={cn(round, 'bg-surface-raised')}><RobotFace kind={actor.agent_kind} size={28} /></span>
  if (actor.kind === 'member' && actor.avatar) return <AvatarHead avatar={actor.avatar} size={36} />
  const Icon = actor.kind === 'external' ? Inbox : actor.kind === 'system' ? Cog : UserRound
  return <span className={cn(round, actor.kind === 'external' ? 'bg-sky text-accent-secondary' : 'bg-surface-raised text-ink-muted')}>
    <Icon size={18} aria-hidden="true" /></span>
}

// The desks' chips in the office's bright colours, the same colour for a desk wherever it appears.
const DESK_COLOURS = ['bg-mint-soft text-accent', 'bg-peach text-warning', 'bg-sky text-accent-secondary', 'bg-ai-soft text-ai']

function deskColour(key: string): string {
  let sum = 0
  for (const char of key) sum = (sum * 31 + char.charCodeAt(0)) % 997
  return DESK_COLOURS[sum % DESK_COLOURS.length]
}

const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [['day', 86_400], ['hour', 3_600], ['minute', 60]]

/** "há 5 min", "ontem": how long ago, in the reader's language. */
export function relativeTime(locale: Locale, iso: string, now: Date): string {
  const seconds = Math.round((new Date(iso).getTime() - now.getTime()) / 1000)
  const format = new Intl.RelativeTimeFormat(locale, { numeric: 'auto', style: 'short' })
  for (const [unit, size] of UNITS) if (Math.abs(seconds) >= size) return format.format(Math.round(seconds / size), unit)
  return format.format(0, 'minute')
}

/** Today, yesterday, or the date: the heading of a day's events. */
function dayHeading(locale: Locale, day: Date, now: Date): string {
  const start = (date: Date) => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
  const days = Math.round((start(now) - start(day)) / 86_400_000)
  if (days === 0) return message(locale, 'panel.events.today')
  if (days === 1) return message(locale, 'panel.events.yesterday')
  return new Intl.DateTimeFormat(locale, { dateStyle: 'full' }).format(day)
}

function EventRow({ event, now, showCase }: { event: OfficeEvent; now: Date; showCase: boolean }) {
  const { locale } = useLocale()
  const exact = new Intl.DateTimeFormat(locale, { dateStyle: 'short', timeStyle: 'short' }).format(new Date(event.at))
  return <li className="flex items-start gap-3 rounded-control px-2 py-2.5 hover:bg-surface-raised">
    <ActorFace actor={event.actor} />
    <div className="flex min-w-0 flex-1 flex-col gap-1">
      <p className="font-semibold text-ink">{eventSentence(locale, event)}</p>
      <p className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
        <time dateTime={event.at} title={exact}><span aria-hidden="true">{relativeTime(locale, event.at, now)}</span>
          <span className="sr-only">{exact}</span></time>
        {event.desk && <Badge className={deskColour(event.desk.key)}>{event.desk.title}</Badge>}
        {showCase && event.case && <a href={`/cases/${event.case.id}`} className="font-mono font-bold text-accent hover:underline focus-visible:ring-2 focus-visible:ring-focus outline-none">
          {event.case.code}</a>}
        {event.simulation && <SimulationChip locale={locale} />}
      </p>
    </div>
  </li>
}

/** The events grouped by day, newest first: a heading per day and a list under it. On a case's page the case's code
 * is left out (`showCase`). */
export function EventList({ events, now = new Date(), showCase = true, headingLevel = 'h2' }:
  { events: OfficeEvent[]; now?: Date; showCase?: boolean; headingLevel?: 'h2' | 'h3' | 'h4' }) {
  const { locale } = useLocale()
  const days: { key: string; date: Date; events: OfficeEvent[] }[] = []
  for (const event of events) {
    const date = new Date(event.at)
    const key = `${date.getFullYear()}-${date.getMonth() + 1}-${date.getDate()}`
    if (days.at(-1)?.key !== key) days.push({ key, date, events: [] })
    days.at(-1)!.events.push(event)
  }
  const Heading = headingLevel
  return <div className="flex flex-col gap-4">
    {days.map(day => <section key={day.key} aria-labelledby={`events-${day.key}`} className="flex flex-col gap-1">
      <Heading id={`events-${day.key}`} className="text-xs font-extrabold tracking-widest text-ink-muted uppercase">
        {dayHeading(locale, day.date, now)}</Heading>
      <ul className="flex flex-col">{day.events.map(event => <EventRow key={event.id} event={event} now={now} showCase={showCase} />)}</ul>
    </section>)}
  </div>
}
