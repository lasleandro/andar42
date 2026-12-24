import type { FlowContent, FlowNode, Palette } from '../../services/builder'

// The canvas edits a flow's definition, never a drawing of it (roadmap WB2): every change here is a new definition,
// saved through the server, which checks it. These functions keep no rule of their own beyond the shape of a node.

/** One way out of a node, drawn as a handle: a task's decision, a call's ok/unknown/denied, a decision's condition
 * or its `otherwise`, a timer's or a step's `next`, a subflow's outcome. */
export type Exit = { handle: string; label: string; target: string | null }
export type FlowEdge = { id: string; source: string; target: string; handle: string; label: string }

export const CALL_EXITS = ['ok', 'unknown', 'denied'] as const
export const NODE_TYPES = ['human.task', 'connector.call', 'decision', 'wait.timer', 'subflow', 'native.step', 'conclusion'] as const
export type NodeType = typeof NODE_TYPES[number]

type Condition = { ref: string; equals: unknown; then: string }
const routesOf = (node: FlowNode) => (node.routes ?? {}) as Record<string, string>
const conditionsOf = (node: FlowNode) => (node.when ?? []) as Condition[]

export function exitsOf(node: FlowNode, palette?: Palette | null): Exit[] {
  const limit: Exit[] = node.max_visits ? [{ handle: 'on_limit', label: 'on_limit', target: (node.on_limit as string | undefined) ?? null }] : []
  return [...ownExits(node, palette), ...limit]
}

function ownExits(node: FlowNode, palette?: Palette | null): Exit[] {
  const routes = routesOf(node)
  const route = (key: string): Exit => ({ handle: `route:${key}`, label: key, target: routes[key] ?? null })
  switch (node.type) {
    case 'human.task': return ((node.decisions ?? []) as string[]).map(route)
    case 'connector.call': return CALL_EXITS.map(route)
    case 'subflow': {
      const outcomes = palette?.flows.find(flow => flow.id === node.flow)?.outcomes ?? []
      return [...new Set([...outcomes, ...Object.keys(routes)])].map(route)
    }
    case 'decision': return [
      ...conditionsOf(node).map((condition, index) => ({ handle: `when:${index}`, label: `${condition.ref} = ${String(condition.equals)}`, target: condition.then || null })),
      { handle: 'otherwise', label: 'otherwise', target: (node.otherwise as string | undefined) ?? null }]
    case 'wait.timer': case 'native.step': return [{ handle: 'next', label: 'next', target: (node.next as string | undefined) ?? null }]
    default: return []
  }
}

export function edgesOf(flow: FlowContent, palette?: Palette | null): FlowEdge[] {
  return Object.entries(flow.nodes).flatMap(([source, node]) => exitsOf(node, palette)
    .filter(exit => exit.target !== null && exit.target in flow.nodes)
    .map(exit => ({ id: `${source}:${exit.handle}`, source, target: exit.target as string, handle: exit.handle, label: exit.label })))
}

const withNode = (flow: FlowContent, key: string, node: FlowNode): FlowContent => ({ ...flow, nodes: { ...flow.nodes, [key]: node } })

/** The flow with one exit of `source` going to `target`. `null` takes the exit away: a decision's `otherwise` is left
 * out, and any other exit, which a definition cannot leave out, goes back to the flow's end (as when its target is
 * removed). */
export function setExit(flow: FlowContent, source: string, handle: string, target: string | null): FlowContent {
  if (!flow.nodes[source]) return flow
  if (target === null && handle !== 'otherwise') {
    const [ended, end] = anEnd(flow)
    return setExit(ended, source, handle, end)
  }
  const node = flow.nodes[source]
  if (handle.startsWith('route:')) return withNode(flow, source, { ...node, routes: { ...routesOf(node), [handle.slice('route:'.length)]: target } })
  if (handle.startsWith('when:')) {
    const index = Number(handle.slice('when:'.length))
    return withNode(flow, source, { ...node, when: conditionsOf(node).map((c, i) => i === index ? { ...c, then: target } : c) })
  }
  const field = handle === 'otherwise' || handle === 'on_limit' ? handle : 'next'
  const changed = { ...node }
  if (target === null) delete changed[field]
  else changed[field] = target
  return withNode(flow, source, changed)
}

/** Each key with the target it had, else `end`: the routes a definition requires, one per decision or outcome. */
const routesFor = (keys: string[], routes: Record<string, string>, end: string) =>
  Object.fromEntries(keys.map(key => [key, routes[key] ?? end]))

/** A task with new decisions, its routes following them (a definition names one route per decision): a decision it
 * kept keeps its target, a new one ends the flow until it is drawn elsewhere. */
export function withDecisions(node: FlowNode, decisions: string[], end: string): FlowNode {
  return { ...node, decisions, routes: routesFor(decisions, routesOf(node), end) }
}

/** A subflow step calling another flow: its version, no inputs yet, and a route per outcome of that flow. */
export function callingFlow(node: FlowNode, called: Palette['flows'][number], end: string): FlowNode {
  return { ...node, flow: called.id, version: called.version, inputs: {}, routes: routesFor(called.outcomes, routesOf(node), end) }
}

/** A key not used yet: `base`, else `base_2`, `base_3`... */
export function freeKey(flow: FlowContent, base: string): string {
  const clean = base.toLowerCase().replace(/[^a-z0-9_]/g, '_').replace(/^[^a-z]+/, '') || 'step'
  if (!(clean in flow.nodes)) return clean
  let n = 2
  while (`${clean}_${n}` in flow.nodes) n += 1
  return `${clean}_${n}`
}

/** The flow's first conclusion, where a new node's exits go until they are drawn; one is added when there is none. */
function anEnd(flow: FlowContent): [FlowContent, string] {
  const found = Object.entries(flow.nodes).find(([, node]) => node.type === 'conclusion')
  if (found) return [flow, found[0]]
  const key = freeKey(flow, 'end')
  return [withNode(flow, key, { type: 'conclusion', outcome: 'done' }), key]
}

function blank(type: NodeType, end: string, palette: Palette | null | undefined, inputs: string[], chosen?: string): FlowNode {
  switch (type) {
    case 'human.task': return { type, title: '', role: palette?.roles[0] ?? 'team', decisions: ['done'], routes: { done: end }, due: 'P1D' }
    case 'connector.call': {
      const capability = chosen ?? palette?.capabilities.find(c => c.parameters.length === 0)?.key ?? 'case.open'
      return { type, title: '', capability, routes: { ok: end, unknown: end, denied: end } }
    }
    case 'decision': return { type, title: '', when: [{ ref: `inputs.${inputs[0] ?? 'value'}`, equals: true, then: end }], otherwise: end }
    case 'wait.timer': return { type, title: '', duration: 'P1D', owner: palette?.roles[0] ?? 'team', next: end }
    case 'subflow': {
      const flow = palette?.flows[0]
      return { type, title: '', flow: flow?.id ?? 'flow', version: flow?.version ?? 1, routes: { [flow?.outcomes[0] ?? 'done']: end } }
    }
    case 'native.step': return { type, title: '', function: palette?.functions[0]?.key ?? 'function', next: end }
    case 'conclusion': return { type, outcome: 'done' }
  }
}

/** The flow with a new node of `type` (an action calling `capability`, when one was dragged), its exits ending the
 * flow until they are drawn elsewhere. */
export function addNode(flow: FlowContent, type: NodeType, palette?: Palette | null, capability?: string): { flow: FlowContent; key: string } {
  const [ended, end] = type === 'conclusion' ? [flow, ''] : anEnd(flow)
  const key = freeKey(ended, capability?.split('.').at(-1) ?? type.split('.').at(-1) as string)
  return { flow: withNode(ended, key, blank(type, end, palette, Object.keys(flow.inputs ?? {}), capability)), key }
}

/** A copy of a node under a new key, with the same exits (copy and paste). */
export function duplicateNode(flow: FlowContent, key: string): { flow: FlowContent; key: string } {
  const node = flow.nodes[key]
  if (!node) return { flow, key }
  const copy = freeKey(flow, `${key}_copy`)
  return { flow: withNode(flow, copy, structuredClone(node)), key: copy }
}

const EXIT_FIELDS = ['routes', 'then', 'otherwise', 'next', 'on_limit']
const KEY_FIELDS = ['approval', 'separate_from']

/** Every exit pointing at `key` to `exitTo`, every other mention of it (an approval, a separated task) to `keyTo`
 * (`null` takes it away), and every reference reading it (`key.output`) to `keyTo` when there is one. */
function retarget(flow: FlowContent, key: string, exitTo: string, keyTo: string | null): FlowContent {
  const visit = (value: unknown, field: 'exit' | 'key' | null): unknown => {
    if (typeof value === 'string') {
      if (value === key && field) return field === 'exit' ? exitTo : keyTo
      return keyTo !== null && value.startsWith(`${key}.`) ? `${keyTo}${value.slice(key.length)}` : value
    }
    if (Array.isArray(value)) return value.map(item => visit(item, field)).filter(item => item !== null)
    if (value && typeof value === 'object') {
      return Object.fromEntries(Object.entries(value)
        .map(([name, inner]) => [name, visit(inner, EXIT_FIELDS.includes(name) ? 'exit' : KEY_FIELDS.includes(name) ? 'key' : field)])
        .filter(([, inner]) => inner !== null))
    }
    return value
  }
  const nodes = Object.fromEntries(Object.entries(flow.nodes).map(([k, node]) => [k, visit(node, null) as FlowNode]))
  return { ...flow, nodes, start: flow.start === key ? exitTo : flow.start }
}

/** The flow without the node: exits that went to it end the flow instead (the problems then say what to redraw). */
export function removeNode(flow: FlowContent, key: string): FlowContent {
  if (!(key in flow.nodes) || Object.keys(flow.nodes).length === 1) return flow
  const nodes = { ...flow.nodes }
  delete nodes[key]
  const [ended, end] = anEnd({ ...flow, nodes })
  const cleared = retarget(ended, key, end, null)
  return flow.start === key ? { ...cleared, start: Object.keys(nodes)[0] } : cleared
}

/** The flow with a node under a new key, every exit and reference following it. */
export function renameNode(flow: FlowContent, from: string, to: string): FlowContent {
  if (!(from in flow.nodes) || to in flow.nodes || !/^[a-z](?:_?[a-z0-9])*$/.test(to)) return flow
  const nodes = Object.fromEntries(Object.entries(flow.nodes).map(([k, node]) => [k === from ? to : k, node]))
  return retarget({ ...flow, nodes }, from, to, to)
}

/** The flow with a new node put on the exit `handle` of `source` (n8n's "+" on an output or on a connection): the
 * exit goes to the new node and the new node's first exit to where the exit went before, so nothing is cut. */
export function insertAt(flow: FlowContent, source: string, handle: string, type: NodeType, palette?: Palette | null,
  capability?: string): { flow: FlowContent; key: string } {
  const before = exitsOf(flow.nodes[source] ?? { type: 'conclusion' }, palette).find(exit => exit.handle === handle)?.target ?? null
  const added = addNode(flow, type, palette, capability)
  const first = exitsOf(added.flow.nodes[added.key], palette)[0]
  const chained = first && before && before in added.flow.nodes ? setExit(added.flow, added.key, first.handle, before) : added.flow
  return { flow: setExit(chained, source, handle, added.key), key: added.key }
}

/** The flow starting at `key`. */
export function setStart(flow: FlowContent, key: string): FlowContent {
  return key in flow.nodes ? { ...flow, start: key } : flow
}
