import { useEffect, useMemo, useState } from 'react'
import { Background, Handle, MarkerType, Position, ReactFlow, type Edge, type Node, type NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { AvatarHead, RobotFace } from '../avatars/AvatarHead'
import type { Avatar } from '../avatars/sprites'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getNetwork, type Agent, type CaseHandoff, type OfficeNetwork as Network, type PathDesk } from '../services/panel'
import { formatDateTime } from './labels'
import { Timeline, TimelineItem } from '../components/ui/timeline'

const PERIODS = [1, 7, 30] as const
const STEP_X = 270
const STEP_Y = 190
const PEOPLE_SHOWN = 3
const CASE_COLUMNS = 3

type Actor = { name: string; avatar: Avatar }
type DeskData = { title: string; agent: Agent | null; people: Actor[]; active: boolean; caption?: string }

/** A desk in the network: its agent's robot, the people who hold it, and its name. */
function DeskNode({ data }: NodeProps<Node<DeskData>>) {
  return <div className={cn('flex w-52 flex-col gap-2 rounded-panel border bg-surface p-3 shadow-sm',
    data.active ? 'border-warning ring-2 ring-warning/40' : 'border-line')}>
    <Handle type="target" position={Position.Left} className="!opacity-0" />
    <span className="font-bold text-navy">{data.title}</span>
    <span className="flex items-center gap-1">
      {data.agent && <RobotFace kind={data.agent.kind} size={28} label={data.agent.name} />}
      {data.people.slice(0, PEOPLE_SHOWN).map(person => <AvatarHead key={person.name} avatar={person.avatar} size={28} label={person.name} />)}
      {data.people.length > PEOPLE_SHOWN && <span className="text-xs font-bold text-ink-muted">+{data.people.length - PEOPLE_SHOWN}</span>}
    </span>
    {data.caption && <span className="text-xs text-ink-muted">{data.caption}</span>}
    <Handle type="source" position={Position.Right} className="!opacity-0" />
  </div>
}
const NODE_TYPES = { desk: DeskNode }

function edgeOf(id: string, source: string, target: string, count: number, approval: boolean, label?: string): Edge {
  return {
    id, source, target, label: label ?? String(count), animated: !approval,
    markerEnd: { type: MarkerType.ArrowClosed, color: approval ? '#9a5a06' : '#1d6b57' },
    style: { stroke: approval ? '#9a5a06' : '#1d6b57', strokeWidth: 1 + Math.min(5, Math.log2(1 + count)), strokeDasharray: approval ? '6 4' : undefined },
    labelStyle: { fontWeight: 700 },
  }
}

function Graph({ nodes, edges, label }: { nodes: Node<DeskData>[]; edges: Edge[]; label: string }) {
  return <div role="img" aria-label={label} className="h-[26rem] overflow-hidden rounded-panel border border-line bg-surface-raised">
    <ReactFlow nodes={nodes} edges={edges} nodeTypes={NODE_TYPES} fitView nodesDraggable={false} nodesConnectable={false}
      elementsSelectable={false} nodesFocusable={false} edgesFocusable={false} proOptions={{ hideAttribution: true }}>
      <Background gap={24} />
    </ReactFlow>
  </div>
}

/** The office's network (FC6b step 7): who passed cases to whom over a day, a week or 30 days, with the same list in
 * words for screen readers and for anyone who prefers it. */
export function OfficeNetwork({ projectId, columns }: { projectId: number; columns: number }) {
  const { locale } = useLocale()
  const [days, setDays] = useState<typeof PERIODS[number]>(7)
  const [network, setNetwork] = useState<Network | null | 'failed'>(null)

  useEffect(() => { getNetwork(projectId, days).then(setNetwork, () => setNetwork('failed')) }, [projectId, days])

  const graph = useMemo(() => {
    if (!network || network === 'failed') return null
    const nodes: Node<DeskData>[] = network.desks.map((desk, index) => ({
      id: desk.key, type: 'desk', position: { x: (index % columns) * STEP_X, y: Math.floor(index / columns) * STEP_Y },
      data: { title: desk.title, agent: desk.agent, people: desk.people, active: false } }))
    const edges = network.edges.map(e => edgeOf(`${e.from}-${e.to}`, e.from, e.to, e.count, e.approval))
    return { nodes, edges }
  }, [network, columns])
  const titleOf = (key: string) => network && network !== 'failed' ? network.desks.find(d => d.key === key)?.title ?? key : key

  return <div className="flex flex-col gap-4">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div role="group" aria-label={message(locale, 'panel.network.period')} className="inline-flex gap-1 rounded-full border border-line bg-surface p-1">
        {PERIODS.map(period => <button key={period} type="button" aria-pressed={days === period} onClick={() => setDays(period)}
          className="rounded-full px-3 py-1 text-sm font-bold text-ink-muted outline-none focus-visible:ring-2 focus-visible:ring-focus aria-pressed:bg-navy aria-pressed:text-surface">
          {message(locale, `panel.network.days.${period}`)}</button>)}
      </div>
      {network && network !== 'failed' && <span className="text-sm text-ink-muted">{message(locale, 'panel.network.total', { count: network.total })}</span>}
    </div>
    {network === 'failed' && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
    {graph && <Graph nodes={graph.nodes} edges={graph.edges} label={message(locale, 'panel.network.label')} />}
    <Legend />
    {network && network !== 'failed' && <section aria-labelledby="network-text" className="flex flex-col gap-2">
      <h2 id="network-text" className="font-bold text-navy">{message(locale, 'panel.network.text')}</h2>
      {network.edges.length === 0 ? <p className="text-sm text-ink-muted">{message(locale, 'panel.network.empty')}</p>
        : <ol className="flex flex-col gap-1 text-sm">{network.edges.map(e => <li key={`${e.from}-${e.to}`}>
          {message(locale, e.approval ? 'panel.network.edgeApproval' : 'panel.network.edge',
            { from: titleOf(e.from), to: titleOf(e.to), count: e.count })}</li>)}</ol>}
    </section>}
  </div>
}

function Legend() {
  const { locale } = useLocale()
  return <p className="flex flex-wrap gap-4 text-xs text-ink-muted">
    <span className="flex items-center gap-1.5"><span aria-hidden="true" className="inline-block w-6 border-t-2 border-accent" />{message(locale, 'panel.network.legend.agent')}</span>
    <span className="flex items-center gap-1.5"><span aria-hidden="true" className="inline-block w-6 border-t-2 border-dashed border-warning" />{message(locale, 'panel.network.legend.person')}</span>
  </p>
}

/** A case's network: the desks it went through in order, who passed it on at each, and where it is now. */
export function CaseNetwork({ handoffs, path }: { handoffs: CaseHandoff[]; path: PathDesk[] }) {
  const { locale } = useLocale()
  const agentOf = (key: string) => path.find(d => d.key === key)?.agent ?? null
  const current = new Set(path.filter(d => d.state === 'current' || d.state === 'stopped').map(d => d.key))
  const graph = useMemo(() => {
    if (handoffs.length === 0) return null
    const stops = [{ key: handoffs[0].from, title: handoffs[0].from_title, at: null as string | null },
      ...handoffs.map(h => ({ key: h.to, title: h.to_title, at: h.at }))]
    const nodes: Node<DeskData>[] = stops.map((stop, index) => {
      const by = handoffs[index]?.by
      return { id: `${index}`, type: 'desk', position: { x: (index % CASE_COLUMNS) * STEP_X, y: Math.floor(index / CASE_COLUMNS) * STEP_Y },
        data: { title: stop.title, agent: by ? null : agentOf(stop.key), people: by ? [by] : [],
          active: index === stops.length - 1 && current.has(stop.key),
          caption: stop.at ? formatDateTime(locale, stop.at) : undefined } }
    })
    const edges = handoffs.map((h, index) => edgeOf(`${index}`, `${index}`, `${index + 1}`, 1, h.approval, ''))
    return { nodes, edges }
  }, [handoffs, path, locale])  // eslint-disable-line react-hooks/exhaustive-deps

  if (!graph) return <p className="text-ink-muted">{message(locale, 'panel.network.caseEmpty')}</p>
  return <div className="flex flex-col gap-4">
    <Graph nodes={graph.nodes} edges={graph.edges} label={message(locale, 'panel.network.caseLabel')} />
    <Legend />
    <Timeline aria-label={message(locale, 'panel.network.caseText')}>
      {handoffs.map((h, index) => <TimelineItem key={index}>
        <span className="font-semibold text-ink">{message(locale, 'panel.network.handoff', { from: h.from_title, to: h.to_title })}</span>
        <span className="text-xs text-ink-muted">{formatDateTime(locale, h.at)} · {h.by
          ? message(locale, 'panel.network.byPerson', { name: h.by.name })
          : message(locale, 'panel.network.byAgent', { name: agentOf(h.from)?.name ?? 'Andar 42' })}</span>
      </TimelineItem>)}
    </Timeline>
  </div>
}
