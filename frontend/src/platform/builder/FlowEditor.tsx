import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent, type KeyboardEvent, type ReactNode } from 'react'
import {
  Background, BackgroundVariant, MarkerType, MiniMap, ReactFlow, ReactFlowProvider, useReactFlow,
  type Connection, type Edge, type Node, type OnConnectEnd,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { AlertTriangle, LayoutGrid, Maximize, PlayCircle, Plus, Redo2, SlidersHorizontal, Undo2, ZoomIn, ZoomOut } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { layers } from '../../panel/flowLayout'
import { labelOr } from '../../panel/labels'
import type { FlowContent, Palette, Problem } from '../../services/builder'
import { EDGE_KINDS, NODE_KINDS, type ExitData, type StepData } from './canvas'
import { addNode, duplicateNode, edgesOf, exitsOf, insertAt, removeNode, renameNode, setExit, setStart } from './flowModel'
import FlowSettings from './FlowSettings'
import NodeDetails from './NodeDetails'
import type { NodePlace } from './NodeInspector'
import YamlEditor from './YamlEditor'
import PiecesPalette, { PIECE_TYPE, type Piece } from './Palette'
import type { Overlay } from './overlay'

type Point = { x: number; y: number }
type Positions = Record<string, Point>
type View = 'canvas' | 'list' | 'yaml'
/** Where the node panel puts the piece chosen: on an exit (its "+", a connection's "+", a connection dropped on the
 * empty canvas), at a point, or beside the others. */
type Target = { source?: string; handle?: string; at?: Point }

/** The positions to draw: the saved ones, else a layered layout from left to right (n8n's reading direction). */
function placed(flow: FlowContent, saved: Positions, palette: Palette | null): Positions {
  const auto = layers({ id: 0, flow_key: flow.id, version: flow.version, title: '', start: flow.start,
    nodes: Object.keys(flow.nodes).map(key => ({ key, type: flow.nodes[key].type, title: '' })),
    edges: edgesOf(flow, palette).map(edge => ({ source: edge.source, target: edge.target, label: edge.label })) })
  return Object.fromEntries(Object.keys(flow.nodes).map(key => {
    const at = auto.get(key) ?? { x: 0, y: 0 }
    return [key, saved[key] ?? { x: at.x * 1.5, y: at.y * 1.9 }]
  }))
}

/** The steps the canvas opens on: the start and those up to four connections away, so a long flow opens readable at
 * its beginning (the fit button shows it whole). */
function opening(flow: FlowContent, palette: Palette | null): { id: string }[] {
  const edges = edgesOf(flow, palette)
  const seen = new Set([flow.start])
  let layer = [flow.start]
  for (let hop = 0; hop < 4; hop += 1) {
    layer = edges.filter(edge => layer.includes(edge.source) && !seen.has(edge.target)).map(edge => edge.target)
    layer.forEach(key => seen.add(key))
  }
  return [...seen].filter(key => key in flow.nodes).map(id => ({ id }))
}
const TONES: Record<string, string> = { 'human.task': '#e08a1e', 'connector.call': '#196758', decision: '#2c6aa8', 'wait.timer': '#6b4fbb',
  subflow: '#1d3a4f', 'native.step': '#4f7d8c', conclusion: '#c2475a' }

const typing = (target: EventTarget | null) => target instanceof HTMLElement && Boolean(target.closest('input, textarea, select, [contenteditable="true"]'))

export type FlowEditorProps = {
  flow: FlowContent; text: string; positions: Positions; palette: Palette | null; problems: Problem[]
  reach: Record<string, Record<string, string>>
  /** Save the definition (from the canvas, the list or a step's details) or the YAML text; resolves to whether it saved. */
  onSave: (change: { content: FlowContent } | { text: string }) => Promise<boolean>
  onLayout: (positions: Positions) => void
  /** Where a step sits in the office and its words, when the page gives them. */
  placeOf?: (node: string) => NodePlace | undefined
  /** A comparison or a simulated run drawn over this flow, and how to take it away. */
  overlay?: Overlay | null
  onClearOverlay?: () => void
  /** Run this flow in the sandbox (the canvas's "Simular" button, n8n's "test workflow"). */
  onSimulate?: () => void
}

function Editor({ flow, text, positions, palette, problems, reach, onSave, onLayout, overlay, onClearOverlay, placeOf, onSimulate }: FlowEditorProps) {
  const { locale } = useLocale()
  const instance = useReactFlow()
  const frame = useRef<HTMLDivElement>(null)
  const [view, setView] = useState<View>('canvas')
  const [selected, setSelected] = useState<string | null>(null)
  const [selectedEdge, setSelectedEdge] = useState<string | null>(null)
  const [hoveredEdge, setHoveredEdge] = useState<string | null>(null)
  const [opened, setOpened] = useState<string | null>(null)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [panel, setPanel] = useState<Target | null>(() => Object.keys(flow.nodes).length <= 1 ? {} : null)
  const [showProblems, setShowProblems] = useState(false)
  const [past, setPast] = useState<FlowContent[]>([])
  const [future, setFuture] = useState<FlowContent[]>([])
  const [clipboard, setClipboard] = useState<string | null>(null)
  const [where, setWhere] = useState<Positions>(() => placed(flow, positions, palette))
  /** Each node's size as the canvas measured it: a controlled canvas draws a node only once it is given back. */
  const [sizes, setSizes] = useState<Record<string, { width: number; height: number }>>({})
  const [yaml, setYaml] = useState(text)
  const [start] = useState(() => opening(flow, palette))
  useEffect(() => setWhere(current => ({ ...placed(flow, positions, palette), ...current })), [flow, positions, palette])
  useEffect(() => setYaml(text), [text])

  const withProblem = useMemo(() => new Set(problems.map(p => p.node).filter(Boolean)), [problems])

  /** Every change is a new definition, saved; undo and redo save the one they go back to. */
  const change = useCallback(async (next: FlowContent, from: 'edit' | 'undo' | 'redo' = 'edit') => {
    if (!(await onSave({ content: next }))) return false
    if (from === 'edit') { setPast(stack => [...stack, flow]); setFuture([]) }
    if (from === 'undo') { setPast(stack => stack.slice(0, -1)); setFuture(stack => [flow, ...stack]) }
    if (from === 'redo') { setFuture(stack => stack.slice(1)); setPast(stack => [...stack, flow]) }
    return true
  }, [flow, onSave])

  const place = (key: string, point: Point, also: Positions = {}) => {
    const next = { ...where, ...also, [key]: point }
    setWhere(next)
    onLayout(next)
  }
  /** Where a new piece goes: the point it was dropped at, between the exit's node and where the exit went, right of
   * the exit's node, or the middle of what the canvas shows. */
  function pointFor(target: Target): Point {
    if (target.at) return target.at
    const source = target.source ? where[target.source] : undefined
    const before = target.source && target.handle
      ? exitsOf(flow.nodes[target.source], palette).find(exit => exit.handle === target.handle)?.target : undefined
    const after = before ? where[before] : undefined
    if (source && after) return { x: (source.x + after.x) / 2, y: (source.y + after.y) / 2 + 40 }
    if (source) return { x: source.x + 300, y: source.y }
    const box = frame.current?.getBoundingClientRect()
    return box ? instance.screenToFlowPosition({ x: box.left + box.width / 2, y: box.top + box.height / 2 }) : { x: 0, y: 0 }
  }
  /** The point, moved down until no step sits there, so a new step never covers another. */
  function free(point: Point): Point {
    let at = point
    while (Object.values(where).some(other => Math.abs(other.x - at.x) < 250 && Math.abs(other.y - at.y) < 140)) at = { ...at, y: at.y + 160 }
    return at
  }
  function add(piece: Piece, target: Target = panel ?? {}) {
    const onExit = Boolean(target.source && target.handle)
    const added = onExit
      ? insertAt(flow, target.source as string, target.handle as string, piece.type, palette, piece.capability)
      : addNode(flow, piece.type, palette, piece.capability)
    // a flow that starts at its end (a new template's) starts at the first step put in it, which goes to that end,
    // drawn where the end was; the end moves right
    const startsAtEnd = !onExit && piece.type !== 'conclusion' && flow.nodes[flow.start]?.type === 'conclusion'
    const end = where[flow.start]
    if (startsAtEnd) added.flow = setStart(added.flow, added.key)
    if (startsAtEnd && end && !target.at) place(added.key, end, { [flow.start]: { x: end.x + 340, y: end.y } })
    else place(added.key, free(pointFor(target)))
    setPanel(null)
    void change(added.flow).then(saved => { if (saved) { setSelected(added.key); setSelectedEdge(null) } })
  }
  function connect(connection: Connection) {
    if (connection.source && connection.sourceHandle && connection.target) {
      void change(setExit(flow, connection.source, connection.sourceHandle, connection.target))
    }
  }
  /** A connection's end dragged to another step (draw.io's reconnect): the exit follows it; dragged to another exit,
   * that exit takes it and the old one goes back to the flow's end. */
  function reconnect(old: Edge, connection: Connection) {
    if (!connection.source || !connection.sourceHandle || !connection.target) return
    const moved = setExit(flow, connection.source, connection.sourceHandle, connection.target)
    const same = old.source === connection.source && old.sourceHandle === connection.sourceHandle
    void change(same ? moved : setExit(moved, old.source, old.sourceHandle ?? '', null))
  }
  /** A connection dropped on the empty canvas opens the panel: the piece chosen goes there, on that exit. */
  const connectEnd: OnConnectEnd = (event, state) => {
    if (state.isValid || !state.fromNode || !state.fromHandle?.id || state.fromHandle.type !== 'source') return
    const point = 'changedTouches' in event ? event.changedTouches[0] : event
    setPanel({ source: state.fromNode.id, handle: state.fromHandle.id, at: instance.screenToFlowPosition({ x: point.clientX, y: point.clientY }) })
  }
  function drop(event: DragEvent) {
    const data = event.dataTransfer.getData(PIECE_TYPE)
    if (!data) return
    event.preventDefault()
    add(JSON.parse(data) as Piece, { at: instance.screenToFlowPosition({ x: event.clientX, y: event.clientY }) })
  }
  function duplicate(key: string | null) {
    if (!key || !(key in flow.nodes)) return
    const copied = duplicateNode(flow, key)
    place(copied.key, { x: (where[key]?.x ?? 0) + 40, y: (where[key]?.y ?? 0) + 60 })
    void change(copied.flow).then(saved => { if (saved) setSelected(copied.key) })
  }
  function remove(key: string) {
    void change(removeNode(flow, key))
    setSelected(null)
    setOpened(null)
  }
  function removeEdge(id: string) {
    const edge = edgesOf(flow, palette).find(item => item.id === id)
    if (edge) void change(setExit(flow, edge.source, edge.handle, null))
    setSelectedEdge(null)
  }
  function relayout() {
    const fresh = placed(flow, {}, palette)
    setWhere(fresh)
    onLayout(fresh)
    window.setTimeout(() => { void instance.fitView({ duration: 300, maxZoom: 1.1, padding: 0.2 }) }, 0)
  }
  function focus(node: string | null) {
    if (!node || !(node in flow.nodes)) return
    setSelected(node)
    setView('canvas')
    setShowProblems(false)
    const point = where[node]
    if (point) void instance.setCenter(point.x + 120, point.y + 40, { zoom: 1.2, duration: 300 })
  }
  const undo = () => { if (past.length) void change(past[past.length - 1], 'undo') }
  const redo = () => { if (future.length) void change(future[0], 'redo') }

  /** The canvas's keys, after n8n and draw.io: Tab opens the panel (after the selected step), Enter opens the step,
   * Delete takes away the selected step or connection, and Ctrl (or Cmd) with Z, Y, C, V and D. */
  function onKey(event: KeyboardEvent) {
    if (typing(event.target) || opened || settingsOpen) return
    const mod = event.ctrlKey || event.metaKey
    const key = event.key.toLowerCase()
    const handled = () => event.preventDefault()
    if (event.key === 'Tab' && !mod && !event.shiftKey && view !== 'yaml') {
      const first = selected ? exitsOf(flow.nodes[selected], palette)[0] : undefined
      handled(); setPanel(first && selected ? { source: selected, handle: first.handle } : {})
    } else if (event.key === 'Escape') { setPanel(null); setSelected(null); setSelectedEdge(null) }
    else if (event.key === 'Enter' && selected) { handled(); setOpened(selected) }
    else if ((event.key === 'Delete' || event.key === 'Backspace') && (selected || selectedEdge)) {
      handled(); if (selected) remove(selected); else if (selectedEdge) removeEdge(selectedEdge)
    } else if (mod && key === 'z' && !event.shiftKey) { handled(); undo() }
    else if (mod && (key === 'y' || (key === 'z' && event.shiftKey))) { handled(); redo() }
    else if (mod && key === 'c' && selected) { handled(); setClipboard(selected) }
    else if (mod && key === 'v' && clipboard) { handled(); duplicate(clipboard) }
    else if (mod && key === 'd' && selected) { handled(); duplicate(selected) }
  }

  const nodes: Node<StepData>[] = Object.entries(flow.nodes).map(([key, node]) => ({
    id: key, type: 'step', position: where[key] ?? { x: 0, y: 0 }, selected: key === selected, measured: sizes[key],
    data: { node, nodeKey: key, exits: exitsOf(node, palette), problem: withProblem.has(key), start: key === flow.start, mark: overlay?.marks[key],
      onPlus: handle => setPanel({ source: key, handle }), onOpen: () => setOpened(key), onDuplicate: () => duplicate(key),
      onStart: () => void change(setStart(flow, key)), onRemove: () => remove(key) },
  }))
  const marked = new Set(overlay?.edges ?? [])
  const edges: Edge<ExitData>[] = edgesOf(flow, palette).map(edge => ({ id: edge.id, type: 'exit', source: edge.source, target: edge.target,
    sourceHandle: edge.handle, markerEnd: { type: MarkerType.ArrowClosed, width: 18, height: 18 }, selected: edge.id === selectedEdge,
    animated: marked.has(edge.id),
    data: { label: edge.label, hovered: edge.id === hoveredEdge, marked: marked.has(edge.id),
      onInsert: () => setPanel({ source: edge.source, handle: edge.handle }), onRemove: () => removeEdge(edge.id) } }))

  const panelContext = panel?.source && panel.handle
    ? message(locale, 'admin.builder.addingAfter', { node: flow.nodes[panel.source]?.title || panel.source,
      exit: exitsOf(flow.nodes[panel.source], palette).find(exit => exit.handle === panel.handle)?.label ?? panel.handle })
    : undefined
  const firstExitOfSelected = selected && selected in flow.nodes ? exitsOf(flow.nodes[selected], palette)[0] : undefined
  const tool = (label: string, onClick: () => void, icon: ReactNode, disabled = false) =>
    <button type="button" aria-label={label} title={label} disabled={disabled} onClick={onClick}
      className="rounded-control p-2 text-navy hover:bg-mint-soft disabled:opacity-40 focus-visible:ring-2 focus-visible:ring-focus outline-none">{icon}</button>

  return <div ref={frame} className="studio-stage" tabIndex={-1} onKeyDown={onKey}>
    {view === 'canvas' && <>
      <div className="studio-canvas" role="group" aria-label={message(locale, 'admin.builder.canvas', { flow: flow.title ?? flow.id })}
        onDragOver={event => { if (event.dataTransfer.types.includes(PIECE_TYPE)) { event.preventDefault(); event.dataTransfer.dropEffect = 'copy' } }}
        onDrop={drop}>
        <ReactFlow nodes={nodes} edges={edges} nodeTypes={NODE_KINDS} edgeTypes={EDGE_KINDS} fitView fitViewOptions={{ nodes: start, maxZoom: 1.1, padding: 0.2 }}
          deleteKeyCode={null} snapToGrid snapGrid={[20, 20]} edgesReconnectable minZoom={0.2}
          onNodeClick={(_, clicked) => { setSelected(clicked.id); setSelectedEdge(null); frame.current?.focus() }}
          onNodeDoubleClick={(_, clicked) => setOpened(clicked.id)}
          onEdgeClick={(_, clicked) => { setSelectedEdge(clicked.id); setSelected(null); frame.current?.focus() }}
          onEdgeMouseEnter={(_, edge) => setHoveredEdge(edge.id)} onEdgeMouseLeave={() => setHoveredEdge(null)}
          onPaneClick={() => { setSelected(null); setSelectedEdge(null); frame.current?.focus() }}
          onConnect={connect} onConnectEnd={connectEnd} onReconnect={reconnect}
          onNodeDragStop={(_, moved) => place(moved.id, moved.position)}
          onNodesChange={changes => {
            const moved = changes.getByType('position').filter(item => item.position)
            const measured = changes.getByType('dimensions').filter(item => item.dimensions)
            if (moved.length) setWhere(current => ({ ...current, ...Object.fromEntries(moved.map(item => [item.id, item.position as Point])) }))
            if (measured.length) setSizes(current => ({ ...current, ...Object.fromEntries(measured.map(item => [item.id, item.dimensions as { width: number; height: number }])) }))
          }}>
          <Background variant={BackgroundVariant.Dots} gap={20} size={1.6} />
          <MiniMap pannable zoomable className="studio-minimap" nodeBorderRadius={6}
            nodeColor={item => TONES[(item.data as StepData).node.type] ?? '#586a78'} ariaLabel={message(locale, 'admin.builder.minimap')} />
        </ReactFlow>
      </div>
      <div className="studio-float bottom-3 left-3 flex items-center gap-0.5 p-1" role="toolbar" aria-label={message(locale, 'admin.builder.canvasTools')}>
        {tool(message(locale, 'admin.builder.zoomIn'), () => void instance.zoomIn({ duration: 200 }), <ZoomIn size={17} aria-hidden="true" />)}
        {tool(message(locale, 'admin.builder.zoomOut'), () => void instance.zoomOut({ duration: 200 }), <ZoomOut size={17} aria-hidden="true" />)}
        {tool(message(locale, 'admin.builder.fit'), () => void instance.fitView({ duration: 300, maxZoom: 1.1, padding: 0.2 }), <Maximize size={17} aria-hidden="true" />)}
        <span className="mx-1 h-6 w-px bg-line" aria-hidden="true" />
        {tool(message(locale, 'admin.builder.undo'), undo, <Undo2 size={17} aria-hidden="true" />, past.length === 0)}
        {tool(message(locale, 'admin.builder.redo'), redo, <Redo2 size={17} aria-hidden="true" />, future.length === 0)}
        {tool(message(locale, 'admin.builder.layout'), relayout, <LayoutGrid size={17} aria-hidden="true" />)}
        <span className="mx-1 h-6 w-px bg-line" aria-hidden="true" />
        {tool(message(locale, 'admin.builder.flowSettings'), () => setSettingsOpen(true), <SlidersHorizontal size={17} aria-hidden="true" />)}
      </div>
      {onSimulate && <div className="studio-float is-bare bottom-4 left-1/2 -translate-x-1/2">
        <Button className="rounded-full px-5 shadow-lg" onClick={onSimulate}><PlayCircle size={18} aria-hidden="true" />{message(locale, 'admin.builder.simulateFlow')}</Button>
      </div>}
    </>}
    {view === 'list' && <div className="studio-scroll"><ol className="mx-auto flex max-w-3xl flex-col gap-2">{Object.entries(flow.nodes).map(([key, item]) =>
      <li key={key}><button type="button" onClick={() => { setSelected(key); setOpened(key) }} aria-pressed={key === selected}
        className="flex w-full flex-wrap items-center gap-2 rounded-control border border-line bg-surface p-3 text-left hover:border-accent focus-visible:ring-2 focus-visible:ring-focus">
        <strong className="text-navy">{item.title || key}</strong>
        <span className="text-xs text-ink-muted">{labelOr(locale, `admin.builder.type.${item.type}`, item.type)}</span>
        {overlay?.marks[key] && <span className={`builder-legend mark-${overlay.marks[key]}`}>{message(locale, `admin.builder.mark.${overlay.marks[key]}`)}</span>}
        <span className="text-xs text-ink-muted">{exitsOf(item, palette).map(exit => `${exit.label} → ${exit.target ?? '-'}`).join(' · ')}</span>
        {withProblem.has(key) && <AlertTriangle size={14} aria-label={message(locale, 'admin.builder.hasProblem')} className="text-danger" />}
      </button></li>)}</ol></div>}
    {view === 'yaml' && <div className="studio-scroll"><div className="mx-auto flex max-w-4xl flex-col gap-2">
      <YamlEditor className="min-h-[60vh]" label={message(locale, 'admin.builder.yaml')} value={yaml} onChange={setYaml} />
      <Button className="self-start" disabled={yaml === text} onClick={() => void onSave({ text: yaml })}>{message(locale, 'admin.save')}</Button>
    </div></div>}
    <div className="studio-float top-3 left-3 flex gap-0.5 p-1" role="tablist" aria-label={message(locale, 'admin.builder.views')}>
      {(['canvas', 'list', 'yaml'] as const).map(name => <button key={name} type="button" role="tab" aria-selected={view === name}
        className={`rounded-control px-3 py-1.5 text-sm font-bold ${view === name ? 'bg-accent text-on-accent' : 'text-navy hover:bg-mint-soft'}`}
        onClick={() => setView(name)}>{message(locale, `admin.builder.view.${name}`)}</button>)}
    </div>
    <div className="studio-float is-bare top-3 left-1/2 flex -translate-x-1/2 flex-col items-center gap-2">
      {problems.length > 0 && <button type="button" aria-expanded={showProblems} onClick={() => setShowProblems(shown => !shown)}
        className="flex items-center gap-1.5 rounded-full border border-danger/40 bg-surface px-3 py-1.5 text-sm font-bold text-danger shadow-sm">
        <AlertTriangle size={15} aria-hidden="true" />{message(locale, 'admin.builder.problems', { count: problems.length })}</button>}
      {showProblems && problems.length > 0 && <section aria-labelledby="builder-problems" className="w-[28rem] max-w-[80vw] rounded-panel border border-danger/40 bg-surface p-4 shadow-lg">
        <h3 id="builder-problems" className="mb-2 font-bold text-danger">{message(locale, 'admin.builder.problems', { count: problems.length })}</h3>
        <ul className="flex max-h-64 flex-col gap-1 overflow-y-auto text-sm">{problems.map((problem, index) => <li key={index}>
          {problem.node && problem.node in flow.nodes
            ? <button type="button" className="font-bold text-accent underline" onClick={() => focus(problem.node)}>{problem.node}</button>
            : <span className="font-bold">{problem.rule}</span>}: {problem.detail}</li>)}</ul>
      </section>}
    </div>
    {overlay && <div role="status" className="studio-float top-16 left-3 flex w-fit max-w-[min(34rem,calc(100%-1.5rem))] flex-wrap items-center gap-2 border-accent-secondary px-3 py-2 text-sm">
      <strong className="text-navy">{message(locale, `admin.builder.overlay.${overlay.kind}`)}</strong>
      {(overlay.kind === 'compare' ? ['added', 'changed'] as const : ['visited', 'waiting'] as const).map(mark =>
        <span key={mark} className={`builder-legend mark-${mark}`}>{message(locale, `admin.builder.mark.${mark}`)}</span>)}
      {overlay.removed.length > 0 && <span className="text-ink-muted">{message(locale, 'admin.builder.removedNodes', { nodes: overlay.removed.join(', ') })}</span>}
      {onClearOverlay && <Button size="sm" variant="ghost" onClick={onClearOverlay}>{message(locale, 'admin.builder.clearOverlay')}</Button>}
    </div>}
    {view !== 'yaml' && !panel && <div className="studio-float is-bare top-3 right-3">
      <Button className="h-11 w-11 rounded-full p-0 shadow-lg" aria-label={message(locale, 'admin.builder.addStep')} title={message(locale, 'admin.builder.addStepKeys')}
        onClick={() => setPanel(firstExitOfSelected && selected ? { source: selected, handle: firstExitOfSelected.handle } : {})}>
        <Plus size={22} aria-hidden="true" /></Button>
    </div>}
    {view !== 'yaml' && panel && <div className="studio-drawer"><PiecesPalette palette={palette} context={panelContext}
      onAdd={piece => add(piece)} onClose={() => setPanel(null)} /></div>}
    {opened && opened in flow.nodes && <NodeDetails flow={flow} nodeKey={opened} palette={palette} reach={reach[opened] ?? {}}
      problems={problems.filter(problem => problem.node === opened)} place={placeOf?.(opened)}
      onChange={changed => void change({ ...flow, nodes: { ...flow.nodes, [opened]: changed } })}
      onRename={key => { const renamed = renameNode(flow, opened, key); if (renamed !== flow) void change(renamed).then(saved => { if (saved) { setOpened(key); setSelected(key) } }) }}
      onRemove={() => remove(opened)} onExit={(handle, target) => void change(setExit(flow, opened, handle, target))}
      onStart={() => void change(setStart(flow, opened))} onOpen={key => setOpened(key)} onClose={() => setOpened(null)} />}
    {settingsOpen && <FlowSettings flow={flow} palette={palette} onSave={change} onClose={() => setSettingsOpen(false)} />}
  </div>
}

/** A flow of a draft in the studio (roadmap WB2): a canvas after n8n's editor, with a list and a YAML view of the same
 * definition. The canvas has no rule of its own: every change goes to the server, which saves it or says why not, and
 * the problems it finds are drawn on the nodes. */
export default function FlowEditor(props: FlowEditorProps) {
  return <ReactFlowProvider><Editor {...props} /></ReactFlowProvider>
}
