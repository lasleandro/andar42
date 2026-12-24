import type { ReactNode } from 'react'
import {
  BaseEdge, EdgeLabelRenderer, Handle, NodeToolbar, Position, getBezierPath,
  type Edge, type EdgeProps, type Node, type NodeProps,
} from '@xyflow/react'
import { AlertTriangle, Copy, Flag, Play, Plus, Settings2, Trash2 } from 'lucide-react'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { labelOr } from '../../panel/labels'
import type { FlowNode } from '../../services/builder'
import type { Exit } from './flowModel'
import type { Mark } from './overlay'
import { TYPE_ICON } from './Palette'

// The studio's canvas pieces, after n8n's editor: a node is a card with its type's icon, its exits listed on its right
// side, each with its own handle and a "+" that puts a new step on it; a connection carries, when pointed at or
// selected, a "+" that puts a step in its middle and a bin that takes it away. Every action is the editor's, which
// changes the definition and saves it; the canvas keeps nothing of its own.

export type StepActions = {
  onPlus: (handle: string) => void; onOpen: () => void; onDuplicate: () => void; onStart: () => void; onRemove: () => void
}
export type StepData = { node: FlowNode; nodeKey: string; exits: Exit[]; problem: boolean; start: boolean; mark?: Mark } & StepActions
export type ExitData = { label: string; hovered: boolean; marked: boolean; onInsert: () => void; onRemove: () => void }

export const tone = (type: string) => `tone-${type.replace('.', '-')}`

function ToolButton({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return <button type="button" aria-label={label} title={label} onClick={event => { event.stopPropagation(); onClick() }}
    className="rounded-control p-1.5 text-ink-muted hover:bg-mint-soft hover:text-navy focus-visible:ring-2 focus-visible:ring-focus outline-none">{children}</button>
}

export function StepNode({ data, selected }: NodeProps<Node<StepData>>) {
  const { locale } = useLocale()
  const { node, nodeKey, exits } = data
  const Icon = TYPE_ICON[node.type]
  const title = node.title || (node.type === 'conclusion' ? String(node.outcome) : nodeKey)
  return <>
    <NodeToolbar isVisible={selected} position={Position.Top} className="studio-toolbar">
      <ToolButton label={message(locale, 'admin.builder.openStep')} onClick={data.onOpen}><Settings2 size={15} aria-hidden="true" /></ToolButton>
      <ToolButton label={message(locale, 'admin.builder.duplicate')} onClick={data.onDuplicate}><Copy size={15} aria-hidden="true" /></ToolButton>
      {!data.start && <ToolButton label={message(locale, 'admin.builder.makeStart')} onClick={data.onStart}><Flag size={15} aria-hidden="true" /></ToolButton>}
      <ToolButton label={message(locale, 'admin.builder.remove')} onClick={data.onRemove}><Trash2 size={15} aria-hidden="true" /></ToolButton>
    </NodeToolbar>
    <div className={`studio-node ${tone(node.type)} ${selected ? 'is-selected' : ''} ${data.problem ? 'has-problem' : ''} ${data.mark ? `mark-${data.mark}` : ''}`}
      onDoubleClick={data.onOpen}>
      {data.start && <span className="studio-start"><Play size={11} aria-hidden="true" />{message(locale, 'admin.builder.start')}</span>}
      {data.mark && <span className="builder-mark">{message(locale, `admin.builder.mark.${data.mark}`)}</span>}
      <Handle type="target" position={Position.Left} className="studio-handle" />
      <div className="flex items-center gap-2.5 p-2.5">
        <span className={`studio-icon ${tone(node.type)}`}>{Icon && <Icon size={18} aria-hidden="true" />}</span>
        <span className="flex min-w-0 flex-col">
          <span className="truncate font-bold text-navy" title={title}>{title}</span>
          <span className="truncate text-[11px] text-ink-muted">{labelOr(locale, `admin.builder.type.${node.type}`, node.type)}</span>
        </span>
        {data.problem && <AlertTriangle size={15} className="ml-auto flex-none text-danger" aria-label={message(locale, 'admin.builder.hasProblem')} />}
      </div>
      {node.note && <p className="px-2.5 pb-2 text-[11px] italic text-ink-muted">{node.note}</p>}
      {exits.length > 0 && <ul className="studio-exits">{exits.map(exit => <li key={exit.handle}>
        <span className="truncate" title={exit.label}>{exit.label}</span>
        <Handle id={exit.handle} type="source" position={Position.Right} className="studio-handle" />
        <button type="button" className="studio-plus nodrag" aria-label={message(locale, 'admin.builder.addAfterExit', { exit: exit.label })}
          onClick={event => { event.stopPropagation(); data.onPlus(exit.handle) }}><Plus size={12} aria-hidden="true" /></button>
      </li>)}</ul>}
    </div>
  </>
}

export function ExitEdge({ id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, markerEnd, data, selected }: EdgeProps<Edge<ExitData>>) {
  const { locale } = useLocale()
  const [path, labelX, labelY] = getBezierPath({ sourceX, sourceY, sourcePosition, targetX, targetY, targetPosition })
  const shown = selected || data?.hovered
  return <>
    <BaseEdge id={id} path={path} markerEnd={markerEnd} className={`${data?.marked ? 'is-marked' : ''} ${selected ? 'is-selected' : ''}`} interactionWidth={24} />
    {data && <EdgeLabelRenderer>
      <div className={`studio-edge-tools nodrag nopan ${shown ? 'is-shown' : ''}`}
        style={{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)` }}>
        <ToolButton label={message(locale, 'admin.builder.insertOn', { exit: data.label })} onClick={data.onInsert}><Plus size={14} aria-hidden="true" /></ToolButton>
        <ToolButton label={message(locale, 'admin.builder.removeLink', { exit: data.label })} onClick={data.onRemove}><Trash2 size={14} aria-hidden="true" /></ToolButton>
      </div>
    </EdgeLabelRenderer>}
  </>
}

export const NODE_KINDS = { step: StepNode }
export const EDGE_KINDS = { exit: ExitEdge }
