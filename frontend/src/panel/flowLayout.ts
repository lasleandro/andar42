import type { FlowGraph } from '../services/flows'

export const LAYER_GAP = 240
export const ROW_GAP = 96

/** A layered layout: each node in the column of its shortest distance from the start, in the order it was reached.
 * Nodes the start does not reach go in a last column. */
export function layers(graph: FlowGraph): Map<string, { x: number; y: number }> {
  const depth = new Map<string, number>([[graph.start, 0]])
  const queue = [graph.start]
  while (queue.length > 0) {
    const node = queue.shift() as string
    for (const edge of graph.edges) {
      if (edge.source !== node || depth.has(edge.target)) continue
      depth.set(edge.target, (depth.get(node) ?? 0) + 1)
      queue.push(edge.target)
    }
  }
  const last = Math.max(0, ...depth.values()) + 1
  const rows = new Map<number, number>()
  const positions = new Map<string, { x: number; y: number }>()
  for (const key of [...depth.keys(), ...graph.nodes.map(n => n.key).filter(k => !depth.has(k))]) {
    const column = depth.get(key) ?? last
    const row = rows.get(column) ?? 0
    rows.set(column, row + 1)
    positions.set(key, { x: column * LAYER_GAP, y: row * ROW_GAP })
  }
  return positions
}

/** The edges a run took: one per consecutive pair of its path (`source>target`). */
export function takenEdges(path: string[]): Set<string> {
  return new Set(path.slice(1).map((node, index) => `${path[index]}>${node}`))
}
