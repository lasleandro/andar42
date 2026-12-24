import type { FlowChange, FlowContent, Palette, SandboxRun } from '../../services/builder'
import { edgesOf } from './flowModel'

// What the canvas draws over a flow (roadmap WB4 steps 1 and 2): the nodes and routes a comparison found changed, or
// the path a simulated run took. Both are read-only marks; the definition is not touched.

export type Mark = 'added' | 'changed' | 'visited' | 'waiting'
export type Overlay = { kind: 'compare' | 'run'; flow: string; marks: Record<string, Mark>; edges: string[]; removed: string[] }

/** The canvas handle of a route as the server's comparison names it (`when[0]`, `ok`, `next`...). */
function handleOf(label: string): string {
  const condition = label.match(/^when\[(\d+)\]$/)
  if (condition) return `when:${condition[1]}`
  return ['otherwise', 'next', 'on_limit'].includes(label) ? label : `route:${label}`
}

/** A flow's differences from a published version: nodes added or changed, routes sent elsewhere, nodes removed. */
export function comparisonOverlay(change: FlowChange): Overlay {
  const marks: Record<string, Mark> = {}
  for (const node of change.nodes_changed) marks[node] = 'changed'
  for (const route of change.routes) if (route.to) marks[route.node] ??= 'changed'
  for (const node of change.nodes_added) marks[node] = 'added'
  return { kind: 'compare', flow: change.flow, marks, removed: change.nodes_removed,
    edges: change.routes.filter(route => route.to).map(route => `${route.node}:${handleOf(route.label)}`) }
}

/** A simulated run's path: each node it passed through, the routes between them, and the tasks waiting a decision. */
export function runOverlay(flowId: string, flow: FlowContent, palette: Palette | null, run: SandboxRun): Overlay {
  const marks: Record<string, Mark> = {}
  for (const step of run.path) marks[step.node] = 'visited'
  for (const task of run.tasks) if (task.status === 'open') marks[task.node] = 'waiting'
  const all = edgesOf(flow, palette)
  const edges = run.path.slice(1).flatMap((step, index) => {
    const from = run.path[index].node
    return all.filter(edge => edge.source === from && edge.target === step.node).slice(0, 1).map(edge => edge.id)
  })
  return { kind: 'run', flow: flowId, marks, edges: [...new Set(edges)], removed: [] }
}
