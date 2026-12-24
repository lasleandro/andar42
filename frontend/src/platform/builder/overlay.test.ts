import { describe, expect, it } from 'vitest'
import type { FlowContent, SandboxRun } from '../../services/builder'
import { comparisonOverlay, runOverlay } from './overlay'

const FLOW: FlowContent = {
  id: 'intake', version: 1, start: 'open',
  nodes: {
    open: { type: 'connector.call', capability: 'case.open', routes: { ok: 'review', unknown: 'stop', denied: 'stop' } },
    review: { type: 'human.task', role: 'team', decisions: ['approved', 'denied'], routes: { approved: 'check', denied: 'stop' }, due: 'P1D' },
    check: { type: 'decision', when: [{ ref: 'open.case', equals: true, then: 'done' }], otherwise: 'stop' },
    done: { type: 'conclusion', outcome: 'done' },
    stop: { type: 'conclusion', outcome: 'stopped' },
  },
}

describe('canvas overlays', () => {
  it('marks what a comparison found: nodes added and changed, routes sent elsewhere, nodes removed', () => {
    const overlay = comparisonOverlay({ flow: 'intake', status: 'changed', nodes_added: ['check'], nodes_removed: ['old'],
      nodes_changed: ['open'], words: [],
      routes: [{ node: 'review', label: 'approved', from: 'done', to: 'check' }, { node: 'check', label: 'when[0]', from: null, to: 'done' },
        { node: 'old', label: 'next', from: 'done', to: null }] })
    expect(overlay.marks).toEqual({ open: 'changed', review: 'changed', check: 'added' })
    expect(overlay.edges).toEqual(['review:route:approved', 'check:when:0'])
    expect(overlay.removed).toEqual(['old'])
  })

  it('draws a simulated run through the routes it took, with the task waiting its decision', () => {
    const run: SandboxRun = { id: 1, flow_key: 'intake', status: 'waiting', outcome: null, effects: [],
      path: [{ node: 'open', visit: 1 }, { node: 'review', visit: 1 }],
      tasks: [{ id: 4, node: 'review', role: 'team', status: 'open', decisions: ['approved', 'denied'], decision: null, digest: 'x' }] }
    const overlay = runOverlay('intake', FLOW, null, run)
    expect(overlay.marks).toEqual({ open: 'visited', review: 'waiting' })
    expect(overlay.edges).toEqual(['open:route:ok'])
  })
})
