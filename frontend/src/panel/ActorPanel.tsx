import { useEffect, useState, type ReactNode } from 'react'
import { Activity, AlertTriangle, HeartPulse, X } from 'lucide-react'
import { RobotFace } from '../avatars/AvatarHead'
import { Badge } from '../components/ui/badge'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getProjectEvents, type OfficeEvent, type OfficeNetwork, type SystemKey } from '../services/panel'
import { PersonFace, SYSTEM_ICONS } from './ActorNetwork'
import { eventSentence, relativeTime } from './EventFeed'
import { decisionWords, personName, placeLabel, stepWords, systemLabel, taskCounts } from './networkWords'

function Section({ title, children }: { title: string; children: ReactNode }) {
  return <section className="flex flex-col gap-1.5">
    <h3 className="text-xs font-bold tracking-wider text-ink-muted uppercase">{title}</h3>
    {children}
  </section>
}

function Rows({ rows }: { rows: { key: string; text: string; count?: number | string; danger?: boolean }[] }) {
  const { locale } = useLocale()
  if (rows.length === 0) return <p className="text-sm text-ink-muted">{message(locale, 'panel.network.panel.nothing')}</p>
  return <ul className="flex flex-col gap-1 text-sm">{rows.map(row => <li key={row.key} className={`flex justify-between gap-3 ${row.danger ? 'text-danger' : 'text-ink'}`}>
    <span>{row.text}</span>{row.count !== undefined && <b>{row.count}</b>}</li>)}</ul>
}

/** The agent's last failure in the period, read from the events under the reader's visibility (roadmap RA3 step 3). */
function LastFailure({ projectId, desk }: { projectId: number; desk: string }) {
  const { locale } = useLocale()
  const [event, setEvent] = useState<OfficeEvent | null>(null)
  useEffect(() => {
    let live = true
    getProjectEvents(projectId, { desk, verb: 'failed', locale }).then(page => { if (live) setEvent(page.data[0] ?? null) }, () => undefined)
    return () => { live = false }
  }, [projectId, desk, locale])
  if (!event) return null
  return <Section title={message(locale, 'panel.network.panel.lastFailure')}>
    <p className="flex gap-2 rounded-xl bg-danger/10 p-3 text-sm text-ink">
      <AlertTriangle size={16} aria-hidden="true" className="mt-0.5 flex-none text-danger" />
      <span><b className="text-danger">{relativeTime(locale, event.at, new Date())}</b><br />{eventSentence(locale, event)}{event.case ? ` · ${event.case.code}` : ''}</span>
    </p>
  </Section>
}

function EventsLink({ projectId, who }: { projectId: number; who: string }) {
  const { locale } = useLocale()
  return <a href={`/events?project=${projectId}&who=${encodeURIComponent(who)}`}
    className="inline-flex items-center gap-2 text-sm font-bold text-accent no-underline hover:underline">
    <Activity size={16} aria-hidden="true" />{message(locale, 'panel.network.panel.events')}</a>
}

function AgentDetails({ network, desk, projectId, showHealth }: { network: OfficeNetwork; desk: string; projectId: number; showHealth: boolean }) {
  const { locale } = useLocale()
  const agent = network.agents.find(a => a.key === desk)!
  const touches = network.touchpoints.filter(t => t.desk === desk)
  const steps = new Map<string, { text: string; done: number; failed: number }>()
  for (const step of touches.flatMap(t => t.steps)) {
    const text = stepWords(locale, step)
    const seen = steps.get(step.node) ?? { text, done: 0, failed: 0 }
    steps.set(step.node, { text, done: Math.max(seen.done, step.done), failed: Math.max(seen.failed, step.failed) })
  }
  const actions = [...network.arrivals.filter(a => a.desk === desk).map(a => ({ key: `arrival:${a.system}`,
    text: message(locale, 'panel.network.words.arrival', { place: systemLabel(locale, a.system), count: a.count }) })),
    ...[...steps].filter(([, s]) => s.done + s.failed > 0).flatMap(([node, s]) => [
      { key: node, text: s.text, count: s.done },
      ...(s.failed ? [{ key: `${node}:failed`, text: message(locale, 'panel.network.touch.failed', { count: s.failed }), danger: true }] : [])])]
  const people = network.tasks.filter(t => t.desk === desk && (t.decided || t.open))
  return <>
    <Section title={message(locale, 'panel.network.panel.actions')}><Rows rows={actions} /></Section>
    <Section title={message(locale, 'panel.network.panel.systems')}>
      <Rows rows={[...network.arrivals.filter(a => a.desk === desk).map(a => ({ key: a.system, text: systemLabel(locale, a.system), count: message(locale, 'panel.network.panel.reads') })),
        ...touches.map(t => ({ key: `${t.system}:${t.access}:${t.place}`, text: placeLabel(locale, t.system, t.place),
          count: message(locale, t.access === 'read' ? 'panel.network.panel.reads' : 'panel.network.panel.writes') }))]} />
    </Section>
    <Section title={message(locale, 'panel.network.panel.people')}>
      {people.length === 0 ? <Rows rows={[]} /> : <ul className="flex flex-col gap-2">{people.map(task => {
        const person = network.people.find(p => p.user_id === task.user_id)
        return person && <li key={task.user_id} className="flex items-center gap-2 text-sm">
          <PersonFace person={person} size={32} />
          <span><b>{personName(locale, person)}</b><br /><span className="text-ink-muted">{taskCounts(locale, [task])}</span></span></li>
      })}</ul>}
      {agent.queue > 0 && <p className="text-sm text-warning">{message(locale, 'panel.network.panel.queue', { count: agent.queue })}</p>}
    </Section>
    <LastFailure projectId={projectId} desk={desk} />
    {showHealth && <a href={`/project-health?project=${projectId}`} className="inline-flex items-center gap-2 text-sm font-bold text-accent no-underline hover:underline">
      <HeartPulse size={16} aria-hidden="true" />{message(locale, 'panel.network.panel.health')}</a>}
    <EventsLink projectId={projectId} who={`agent:${desk}`} />
  </>
}

function PersonDetails({ network, userId, projectId }: { network: OfficeNetwork; userId: number; projectId: number }) {
  const { locale } = useLocale()
  const person = network.people.find(p => p.user_id === userId)!
  const tasks = network.tasks.filter(t => t.user_id === userId)
  const titleOf = (key: string) => network.agents.find(a => a.key === key)?.title ?? key
  return <>
    <Section title={message(locale, 'panel.network.panel.desks')}>
      <Rows rows={person.desks.map(desk => ({ key: desk, text: titleOf(desk) }))} />
    </Section>
    <Section title={message(locale, 'panel.network.panel.decisions')}>
      <Rows rows={tasks.flatMap(task => decisionWords(locale, task).map((text, i) => ({ key: `${task.desk}:${i}`, text })))} />
      {person.open > 0 && <p className="text-sm text-warning">{message(locale, 'panel.network.panel.open', { count: person.open })}</p>}
    </Section>
    {!person.removed && <EventsLink projectId={projectId} who={`member:${userId}`} />}
  </>
}

function SystemDetails({ network, system }: { network: OfficeNetwork; system: SystemKey }) {
  const { locale } = useLocale()
  const agentName = (desk: string) => network.agents.find(a => a.key === desk)?.agent?.name ?? desk
  const rows = [
    ...network.arrivals.filter(a => a.system === system).map(a => ({ key: `arrival:${a.desk}`,
      text: `${agentName(a.desk)} · ${message(locale, 'panel.events.verb.received')}`, count: a.count })),
    ...network.touchpoints.filter(t => t.system === system).map(t => ({ key: `${t.desk}:${t.access}:${t.place}`, danger: t.failed > 0,
      text: `${agentName(t.desk)} ${message(locale, t.access === 'read' ? 'panel.network.panel.reads' : 'panel.network.panel.writes')} · ${placeLabel(locale, t.system, t.place)}`,
      count: t.failed ? `${t.done} · ${message(locale, 'panel.network.touch.failed', { count: t.failed })}` : t.done })),
  ]
  return <Section title={message(locale, 'panel.network.panel.agents')}><Rows rows={rows} /></Section>
}

/** The chosen actor's panel (roadmap RA3): an agent, a person or a system, with what they did in the period. */
export default function ActorPanel({ network, actor, projectId, showHealth, onClose }: {
  network: OfficeNetwork; actor: string; projectId: number; showHealth: boolean; onClose: () => void
}) {
  const { locale } = useLocale()
  const [kind, key] = actor.split(':')
  const agent = kind === 'agent' ? network.agents.find(a => a.key === key) : undefined
  const person = kind === 'member' ? network.people.find(p => String(p.user_id) === key) : undefined
  const system = kind === 'system' ? network.systems.find(s => s.key === key) ?? (SYSTEM_ICONS[key as SystemKey] ? { key: key as SystemKey, state: 'ok' as const } : undefined) : undefined
  if (!agent && !person && !system) return null

  const name = agent ? agent.agent?.name ?? agent.title : person ? personName(locale, person) : systemLabel(locale, system!.key)
  const Icon = system ? SYSTEM_ICONS[system.key] : null
  return <aside aria-label={message(locale, 'panel.network.panel.label', { name })}
    className="flex flex-col gap-4 self-start rounded-panel border border-line bg-surface p-5 shadow-sm">
    <div className="flex items-start gap-3">
      {agent?.agent && <RobotFace kind={agent.agent.kind} size={48} />}
      {person && <PersonFace person={person} size={64} />}
      {Icon && <span aria-hidden="true" className="flex size-12 items-center justify-center rounded-2xl bg-sky text-accent-secondary"><Icon size={24} /></span>}
      <div className="flex min-w-0 flex-1 flex-col">
        <h2 className="text-lg font-bold text-navy">{name}</h2>
        {agent && <span className="text-sm text-ink-muted">{agent.title}{agent.agent && <> · <Badge variant={agent.agent.kind}>{message(locale, `panel.network.kind.${agent.agent.kind}`)}</Badge></>}</span>}
        {person && <span className="text-sm text-ink-muted">{person.functions.join(' · ')}</span>}
        {system && <span className={`text-sm ${system.state === 'ok' ? 'text-success' : 'text-danger'}`}>{message(locale, `panel.network.state.${system.state}`)}</span>}
      </div>
      <button type="button" onClick={onClose} aria-label={message(locale, 'panel.network.panel.close')}
        className="rounded-full p-1 text-ink-muted outline-none hover:bg-surface-raised focus-visible:ring-2 focus-visible:ring-focus"><X size={18} aria-hidden="true" /></button>
    </div>
    {agent?.agent?.does && <p className="text-sm text-ink-muted">{agent.agent.does}</p>}
    {agent && <AgentDetails network={network} desk={agent.key} projectId={projectId} showHealth={showHealth} />}
    {person && <PersonDetails network={network} userId={person.user_id} projectId={projectId} />}
    {system && <SystemDetails network={network} system={system.key} />}
  </aside>
}
