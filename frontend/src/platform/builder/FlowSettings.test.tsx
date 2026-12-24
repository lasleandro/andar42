// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { LocaleProvider } from '../../locale'
import type { FlowContent, Palette } from '../../services/builder'
import FlowSettings from './FlowSettings'

const PALETTE = { node_types: [], capabilities: [], functions: [], flows: [], roles: [], desks: [],
  types: [{ key: 'oficio', states: [] }],
  grammar: { kernel_types: ['entry'], scalar_ranges: [], containers: [], cardinalities: [], parameter_ranges: [], principals: [], value_types: ['text'] },
} as Palette
const FLOW: FlowContent = { id: 'intake', version: 1, title: 'Entrada', start: 'end', nodes: { end: { type: 'conclusion', outcome: 'done' } } }

afterEach(cleanup)

describe('a flow\'s title and inputs', () => {
  it('saves the title and the inputs a run starts with, a reference to a kernel or declared type among them', async () => {
    const onSave = vi.fn(async () => true)
    const onClose = vi.fn()
    render(<LocaleProvider><FlowSettings flow={FLOW} palette={PALETTE} onSave={onSave} onClose={onClose} /></LocaleProvider>)
    expect(screen.queryAllByRole('option')).toEqual([])
    fireEvent.click(screen.getByRole('button', { name: 'Incluir entrada' }))
    expect(screen.getAllByRole('option').map(option => option.textContent)).toEqual(['text', 'ref<entry>', 'ref<oficio>'])
    fireEvent.change(screen.getByLabelText('Nome'), { target: { value: 'entry' } })
    fireEvent.change(screen.getByLabelText('Tipo do valor'), { target: { value: 'ref<entry>' } })
    fireEvent.change(screen.getByLabelText('Título'), { target: { value: 'Entrada do ofício' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))
    await vi.waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(onSave).toHaveBeenCalledWith({ ...FLOW, title: 'Entrada do ofício', inputs: { entry: 'ref<entry>' } })
  })
})
