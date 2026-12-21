import { Background, Handle, MarkerType, Position, ReactFlow, type Edge, type Node, type NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { Briefcase, Cloud, FileText, FolderKanban, HardDrive, HeartPulse, Layers, Mail, Sheet, Sparkles, Users, type LucideIcon } from 'lucide-react'
import { AvatarHead, RobotFace } from '../avatars/AvatarHead'
import { cn } from '../lib/utils'
import { useLocale, type Locale } from '../localeContext'
import { message } from '../messages'
import { labelOr } from '../panel/labels'
import type { AccessRole, ActionKind, ProjectFunction, RoleHolder, Tool } from '../services/admin'
import type { Agent } from '../services/panel'

export const AREA_ICON: Record<string, LucideIcon> = { people: Users, projects: FolderKanban, connections: Cloud, oversight: HeartPulse, work: Briefcase }
export const TOOL_ICON: Record<Tool, LucideIcon> = { drive: HardDrive, sheets: Sheet, docs: FileText, gmail: Mail, model: Sparkles, andar42: Layers }
export const KIND_TONE: Record<ActionKind, string> = {
  view: 'border-line bg-surface text-ink',
  change: 'border-accent-secondary bg-surface text-accent-secondary',
  decide: 'border-warning bg-peach text-warning',
}

const KINDS: ActionKind[] = ['view', 'change', 'decide']
const COLUMN_X = [0, 300, 600]
const PEOPLE_SHOWN = 4
const ACCENT = '#1d6b57'
const WARNING = '#9a5a06'

type Box = {
  title: string; caption?: string; tone: string; width: number
  Icon?: LucideIcon; people?: RoleHolder[]; agent?: Agent | null; actions?: { text: string; kind: ActionKind }[]
  left?: boolean; right?: boolean; top?: boolean; bottom?: boolean
}

/** A box of the diagram: a role or function, an area with its actions, a desk's task, a tool. */
function BoxNode({ data }: NodeProps<Node<Box>>) {
  const { Icon } = data
  return <div style={{ width: data.width }} className={cn('flex flex-col gap-1 rounded-panel border px-3 py-2 shadow-sm', data.tone)}>
    {data.left && <Handle type="target" position={Position.Left} className="!opacity-0" />}
    {data.top && <Handle type="target" position={Position.Top} className="!opacity-0" />}
    <span className="flex items-center gap-2 text-sm font-bold">{Icon && <Icon size={16} aria-hidden="true" className="flex-none" />}{data.title}</span>
    {data.caption && <span className="flex items-center gap-1 text-xs text-ink-muted">
      {data.agent && <RobotFace kind={data.agent.kind} size={20} label={data.agent.name} />}{data.caption}</span>}
    {data.people && data.people.length > 0 && <span className="flex items-center gap-1">
      {data.people.slice(0, PEOPLE_SHOWN).map(person => <AvatarHead key={`${person.user_id}-${person.project}-${person.function}`} avatar={person.avatar} size={24} label={person.name} />)}
      {data.people.length > PEOPLE_SHOWN && <span className="text-xs font-bold text-ink-muted">+{data.people.length - PEOPLE_SHOWN}</span>}
    </span>}
    {data.actions && <ul className="mt-1 flex flex-col gap-1">{data.actions.map(action => <li key={action.text}
      className={cn('rounded-control border bg-surface px-2 py-1 text-xs font-semibold', KIND_TONE[action.kind])}>{action.text}</li>)}</ul>}
    {data.right && <Handle type="source" position={Position.Right} className="!opacity-0" />}
    {data.bottom && <Handle type="source" position={Position.Bottom} className="!opacity-0" />}
  </div>
}
const NODE_TYPES = { box: BoxNode }

function edge(source: string, target: string, label?: string, approval = false): Edge {
  const color = approval ? WARNING : ACCENT
  return { id: `${source}>${target}`, source, target, label, markerEnd: { type: MarkerType.ArrowClosed, color },
    style: { stroke: color, strokeWidth: 1.5, strokeDasharray: approval ? '6 4' : undefined }, labelStyle: { fontWeight: 700, fontSize: 11 } }
}

const box = (id: string, column: number, y: number, data: Box): Node<Box> => ({ id, type: 'box', position: { x: COLUMN_X[column], y }, data })
const middle = (ys: number[]) => ys.length ? (Math.min(...ys) + Math.max(...ys)) / 2 : 0
const unique = <T,>(people: T[], key: (item: T) => number) => people.filter((item, index) => people.findIndex(other => key(other) === key(item)) === index)

/** The role on top, and below it one card per area listing its actions, coloured by what they do. */
export function accessRoleGraph(role: AccessRole, name: string, locale: Locale) {
  const AREA_X = 215
  const ACTION_HEIGHT = 34
  const width = role.areas.length * AREA_X - 30
  const nodes: Node<Box>[] = [{ id: 'role', type: 'box', position: { x: Math.max(0, width / 2 - 125), y: 0 },
    data: { title: name, tone: 'border-accent bg-surface text-navy', width: 250, bottom: true, people: unique(role.people, person => person.user_id) } }]
  const edges = role.areas.map(area => edge('role', `area:${area.key}`))
  role.areas.forEach((area, index) => nodes.push({ id: `area:${area.key}`, type: 'box', position: { x: index * AREA_X, y: 150 },
    data: { title: labelOr(locale, `admin.roles.area.${area.key}`, area.key),
      Icon: AREA_ICON[area.key], tone: 'border-line bg-mint-soft text-accent', width: 200, top: true,
      actions: area.actions.map(action => ({ text: labelOr(locale, `admin.roles.action.${action.key}`, action.key), kind: action.kind })) } }))
  const tallest = Math.max(0, ...role.areas.map(area => area.actions.length))
  return { nodes, edges, height: 150 + 50 + tallest * ACTION_HEIGHT }
}

/** The function, the tasks it decides at their desks, and the tools the flow acts on after them (which decision leads
 * to which call is in the list below the diagram). */
export function functionGraph(fn: ProjectFunction, name: string, locale: Locale) {
  const TASK_STEP = 110
  const TOOL_STEP = 76
  const nodes: Node<Box>[] = []
  const edges: Edge[] = []
  const tools: Tool[] = []
  const links = new Map<string, boolean>()
  fn.tasks.forEach((task, index) => {
    nodes.push(box(`task:${task.node}`, 1, index * TASK_STEP, { title: task.title, tone: 'border-warning bg-peach text-navy', width: 240,
      caption: task.desk ? message(locale, 'admin.roles.atDesk', { desk: task.desk.title }) : undefined, agent: task.desk?.agent,
      left: true, right: true }))
    edges.push(edge('function', `task:${task.node}`))
    for (const decision of task.decisions) {
      for (const effect of decision.effects) {
        if (!tools.includes(effect.tool)) tools.push(effect.tool)
        const key = `${task.node}|${effect.tool}`
        links.set(key, Boolean(links.get(key)) || effect.protected)
      }
    }
  })
  tools.forEach((tool, index) => nodes.push(box(`tool:${tool}`, 2, index * TOOL_STEP, {
    title: message(locale, `admin.roles.tool.${tool}`), Icon: TOOL_ICON[tool], tone: 'border-line bg-surface text-ink', width: 250, left: true })))
  for (const [key, approval] of links) {
    const [task, tool] = key.split('|')
    edges.push(edge(`task:${task}`, `tool:${tool}`, undefined, approval))
  }
  const taskYs = fn.tasks.map((_, index) => index * TASK_STEP)
  nodes.push(box('function', 0, middle(taskYs), { title: name, tone: 'border-accent bg-surface text-navy', width: 220, right: true,
    people: unique(fn.people, person => person.user_id) }))
  const height = Math.max(fn.tasks.length * TASK_STEP, tools.length * TOOL_STEP)
  return { nodes, edges, height: height + 40 }
}

type Graph = { nodes: Node<Box>[]; edges: Edge[]; height: number }

/** The diagram of a role, drawn read-only; its text equivalent is the list below it. The legend explains the kinds
 * of action (an access role) or the effect that needs an approval (a function). */
export function RoleDiagram({ graph, label, legend }: { graph: Graph; label: string; legend: 'kinds' | 'approval' }) {
  const height = Math.min(640, Math.max(280, graph.height + 60))
  const { locale } = useLocale()
  return <div className="flex flex-col gap-2">
    <div role="img" aria-label={label} style={{ height }} className="overflow-hidden rounded-panel border border-line bg-surface-raised">
      <ReactFlow nodes={graph.nodes} edges={graph.edges} nodeTypes={NODE_TYPES} fitView nodesDraggable={false} nodesConnectable={false}
        elementsSelectable={false} nodesFocusable={false} edgesFocusable={false} proOptions={{ hideAttribution: true }}>
        <Background gap={24} />
      </ReactFlow>
    </div>
    <p className="flex flex-wrap gap-4 text-xs text-ink-muted">
      {legend === 'kinds' ? KINDS.map(kind => <span key={kind} className="flex items-center gap-1.5">
        <span aria-hidden="true" className={cn('inline-block size-3 rounded-sm border', KIND_TONE[kind])} />{message(locale, `admin.roles.kind.${kind}`)}</span>)
        : <span className="flex items-center gap-1.5"><span aria-hidden="true" className="inline-block w-6 border-t-2 border-dashed border-warning" />
          {message(locale, 'admin.roles.legend.approval')}</span>}
    </p>
  </div>
}
