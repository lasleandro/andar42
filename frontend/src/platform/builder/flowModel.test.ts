import { describe, expect, it } from 'vitest'
import type { FlowContent } from '../../services/builder'
import { addNode, callingFlow, duplicateNode, edgesOf, exitsOf, insertAt, removeNode, renameNode, setExit, setStart, withDecisions } from './flowModel'

const FLOW: FlowContent = {
  id: 'intake', version: 1, title: 'Entrada', inputs: { entry: 'ref<entry>' }, start: 'open',
  nodes: {
    open: { type: 'connector.call', capability: 'case.open', inputs: { entry: 'inputs.entry' }, routes: { ok: 'review', unknown: 'stop', denied: 'stop' } },
    review: { type: 'human.task', role: 'team', decisions: ['approved', 'denied'], routes: { approved: 'check', denied: 'stop' }, due: 'P1D', bind: ['open.case'] },
    check: { type: 'decision', when: [{ ref: 'open.case', equals: true, then: 'done' }], otherwise: 'stop' },
    send: { type: 'connector.call', capability: 'mail.send_approved', approval: 'review', routes: { ok: 'done', unknown: 'done', denied: 'done' } },
    done: { type: 'conclusion', outcome: 'done' },
    stop: { type: 'conclusion', outcome: 'stopped' },
  },
}

describe('flow model', () => {
  it('gives each node type its typed exits', () => {
    expect(exitsOf(FLOW.nodes.open).map(e => [e.handle, e.target])).toEqual([['route:ok', 'review'], ['route:unknown', 'stop'], ['route:denied', 'stop']])
    expect(exitsOf(FLOW.nodes.review).map(e => e.label)).toEqual(['approved', 'denied'])
    expect(exitsOf(FLOW.nodes.check).map(e => [e.handle, e.target])).toEqual([['when:0', 'done'], ['otherwise', 'stop']])
    expect(exitsOf(FLOW.nodes.done)).toEqual([])
    expect(edgesOf(FLOW)).toHaveLength(10)
  })

  it('adds an action dragged from its capability, with its three outcome exits ending the flow', () => {
    const added = addNode(FLOW, 'connector.call', null, 'mail.send_approved')
    expect(added.key).toBe('send_approved')
    expect(added.flow.nodes.send_approved).toMatchObject({ type: 'connector.call', capability: 'mail.send_approved' })
    expect(exitsOf(added.flow.nodes.send_approved).map(e => [e.label, e.target])).toEqual([['ok', 'done'], ['unknown', 'done'], ['denied', 'done']])
  })

  it('gives a node with a visit limit its on_limit exit, drawn like any other', () => {
    const limited = { ...FLOW.nodes.review, max_visits: 3, on_limit: 'stop' }
    expect(exitsOf(limited).map(e => [e.handle, e.target])).toEqual([['route:approved', 'check'], ['route:denied', 'stop'], ['on_limit', 'stop']])
    const flow = { ...FLOW, nodes: { ...FLOW.nodes, review: limited } }
    expect(setExit(flow, 'review', 'on_limit', 'done').nodes.review.on_limit).toBe('done')
    expect(removeNode(flow, 'stop').nodes.review.on_limit).toBe('done')
  })

  it('draws an exit to a new target and takes an optional one away', () => {
    expect(setExit(FLOW, 'review', 'route:denied', 'done').nodes.review.routes).toEqual({ approved: 'check', denied: 'done' })
    expect(setExit(FLOW, 'check', 'when:0', 'stop').nodes.check.when).toEqual([{ ref: 'open.case', equals: true, then: 'stop' }])
    expect(setExit(FLOW, 'check', 'otherwise', null).nodes.check).not.toHaveProperty('otherwise')
  })

  it('sends an exit taken away back to the end, since only a decision\'s otherwise may be left out of a definition', () => {
    expect(setExit(FLOW, 'review', 'route:approved', null).nodes.review.routes).toEqual({ approved: 'done', denied: 'stop' })
    expect(setExit(FLOW, 'open', 'route:ok', null).nodes.open.routes).toEqual({ ok: 'done', unknown: 'stop', denied: 'stop' })
    expect(setExit(FLOW, 'check', 'when:0', null).nodes.check.when).toEqual([{ ref: 'open.case', equals: true, then: 'done' }])
    const timed = insertAt(FLOW, 'review', 'route:approved', 'wait.timer').flow
    expect(setExit(timed, 'timer', 'next', null).nodes.timer.next).toBe('done')
  })

  it('keeps a task\'s routes in step with its decisions: kept ones keep their target, new ones end the flow', () => {
    expect(withDecisions(FLOW.nodes.review, ['approved', 'returned'], 'done')).toMatchObject({
      decisions: ['approved', 'returned'], routes: { approved: 'check', returned: 'done' } })
  })

  it('keeps a subflow\'s routes in step with the outcomes of the flow it calls', () => {
    const node = { type: 'subflow', flow: 'old', version: 1, inputs: { a: 'inputs.entry' }, routes: { done: 'check', lost: 'stop' } }
    expect(callingFlow(node, { id: 'triage', version: 2, title: '', inputs: {}, outcomes: ['done', 'refused'] }, 'stop')).toEqual({
      type: 'subflow', flow: 'triage', version: 2, inputs: {}, routes: { done: 'check', refused: 'stop' } })
  })

  it('adds a node whose exits end the flow, under a free key', () => {
    const { flow, key } = addNode(FLOW, 'connector.call')
    expect(key).toBe('call')
    expect(flow.nodes.call.routes).toEqual({ ok: 'done', unknown: 'done', denied: 'done' })
    expect(addNode(flow, 'connector.call').key).toBe('call_2')
    const bare: FlowContent = { ...FLOW, nodes: { open: FLOW.nodes.open } }
    const ended = addNode(bare, 'wait.timer')
    expect(ended.flow.nodes.end).toEqual({ type: 'conclusion', outcome: 'done' })
    expect(ended.flow.nodes.timer.next).toBe('end')
  })

  it('renames a node with every exit, reference, approval and the start following it', () => {
    const renamed = renameNode(FLOW, 'review', 'approve')
    expect(Object.keys(renamed.nodes)).toContain('approve')
    expect(renamed.nodes.open.routes).toEqual({ ok: 'approve', unknown: 'stop', denied: 'stop' })
    expect(renamed.nodes.send.approval).toBe('approve')
    expect(renameNode(FLOW, 'open', 'opened').nodes.review.bind).toEqual(['opened.case'])
    expect(renameNode(FLOW, 'open', 'opened').start).toBe('opened')
    expect(renameNode(FLOW, 'open', 'review')).toBe(FLOW)
  })

  it('removes a node: its exits end the flow and the approval naming it goes', () => {
    const removed = removeNode(FLOW, 'review')
    expect(removed.nodes).not.toHaveProperty('review')
    expect(removed.nodes.open.routes).toEqual({ ok: 'done', unknown: 'stop', denied: 'stop' })
    expect(removed.nodes.send).not.toHaveProperty('approval')
    expect(removeNode(FLOW, 'open').start).toBe('review')
  })

  it('copies a node under a new key with the same exits', () => {
    const { flow, key } = duplicateNode(FLOW, 'review')
    expect(key).toBe('review_copy')
    expect(flow.nodes.review_copy).toEqual(FLOW.nodes.review)
  })

  it('inserts a step on an exit, chaining it to where the exit went, and sets the start', () => {
    const { flow, key } = insertAt(FLOW, 'review', 'route:approved', 'wait.timer')
    expect(key).toBe('timer')
    expect(flow.nodes.review.routes).toEqual({ approved: 'timer', denied: 'stop' })
    expect(flow.nodes.timer).toMatchObject({ type: 'wait.timer', next: 'check', owner: 'team' })  // a wait needs a role answering for it
    expect(insertAt(FLOW, 'check', 'otherwise', 'conclusion').flow.nodes.check.otherwise).toBe('conclusion')
    expect(setStart(FLOW, 'review').start).toBe('review')
    expect(setStart(FLOW, 'nowhere')).toBe(FLOW)
  })
})
