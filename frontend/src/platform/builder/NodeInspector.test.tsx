// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { LocaleProvider } from '../../locale'
import type { FlowNode, Palette } from '../../services/builder'
import NodeInspector from './NodeInspector'

afterEach(cleanup)

const PALETTE = { node_types: [], functions: [], flows: [{ id: 'review', version: 1, title: 'Revisão', inputs: {}, outcomes: ['done'] }], roles: [], desks: [], types: [],
  capabilities: [
    { key: 'entry.classify', system: 'gmail', protected: false, touches: [{ system: 'gmail', access: 'read' }, { system: 'model', access: 'read' }], parameters: [] },
    { key: 'case.reserve', system: 'records', protected: false, touches: [{ system: 'records', access: 'write' }], parameters: [] }],
  model_profiles: [{ key: 'quick', description: 'Classificar mensagens' }, { key: 'careful', description: 'Ler notas' }],
  libraries: [{ library: 'triagem', version: 2, id: 'triage', title: 'Triagem', inputs: { amount: 'number' }, outcomes: ['large', 'small'] }],
} as unknown as Palette

function renderNode(node: FlowNode, onChange = vi.fn()) {
  render(<LocaleProvider><NodeInspector nodeKey="step" node={node} palette={PALETTE} reach={{}} problems={[]}
    others={{ tasks: [], end: 'done', modelSteps: [] }} onChange={onChange} onRename={vi.fn()} onRemove={vi.fn()} /></LocaleProvider>)
  return onChange
}

describe('a model step\'s profile (MS5)', () => {
  it('offers the template\'s profiles to a step that works with the model, the office\'s default when none is chosen', () => {
    const node = { type: 'connector.call', capability: 'entry.classify', routes: {} } as FlowNode
    const onChange = renderNode(node)
    const profile = screen.getByLabelText('Perfil de modelo de IA') as HTMLSelectElement
    expect(Array.from(profile.options).map(option => option.text))
      .toEqual(['O modelo padrão do escritório', 'quick · Classificar mensagens', 'careful · Ler notas'])
    fireEvent.change(profile, { target: { value: 'quick' } })
    expect(onChange).toHaveBeenCalledWith({ ...node, model: 'quick' })
  })

  it('offers none to a step that does not work with the model', () => {
    renderNode({ type: 'connector.call', capability: 'case.reserve', routes: {} } as FlowNode)
    expect(screen.queryByLabelText('Perfil de modelo de IA')).toBeNull()
  })
})

describe('a library\'s flow as a subflow (MS6)', () => {
  it('offers the libraries\' flows beside the template\'s, and calls one by its library and version', () => {
    const node = { type: 'subflow', flow: 'review', version: 1, routes: { done: 'done' } } as FlowNode
    const onChange = renderNode(node)
    const flow = screen.getByLabelText('Fluxo') as HTMLSelectElement
    expect(Array.from(flow.options).map(option => option.text)).toEqual(['Revisão', 'Triagem · biblioteca triagem, versão 2'])
    fireEvent.change(flow, { target: { value: 'triagem/2/triage' } })
    expect(onChange).toHaveBeenCalledWith({ ...node, library: 'triagem', flow: 'triage', version: 2, inputs: {},
      routes: { large: 'done', small: 'done' } })
  })
})
