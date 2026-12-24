// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useState, type ReactNode } from 'react'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { LocaleProvider } from '../../../locale'
import type { FlowContent, Palette } from '../../../services/builder'
import OfficeForm, { type Office } from './OfficeForm'
import OntologyForm, { type Ontology } from './OntologyForm'
import PartEditor from './PartEditor'
import PlanForm, { type Plan } from './PlanForm'
import PoliciesForm, { type Policies } from './PoliciesForm'
import SettingsForm, { type Settings } from './SettingsForm'
import WordsForm, { type Vocabulary } from './WordsForm'

const PALETTE: Palette = {
  node_types: [], functions: [], roles: ['financeiro'], desks: [],
  capabilities: [{ key: 'object.transition', system: 'andar42', protected: true, parameters: [{ name: 'type', choices: ['invoice'] }] }],
  flows: [{ id: 'invoice_watch', version: 1, title: 'Watch', inputs: {}, outcomes: ['paid'] }],
  types: [{ key: 'invoice', states: ['received', 'approved'], attributes: [{ name: 'amount', range: 'money', required: true }] }],
  grammar: { kernel_types: ['case', 'entry'], scalar_ranges: ['text', 'money', 'choice'], containers: ['case', 'project'],
    cardinalities: ['many_to_one', 'one_to_one'], parameter_ranges: ['money', 'number', 'text'], principals: ['creator'] },
}
const FLOW: FlowContent = { id: 'invoice_watch', version: 1, title: 'Watch', start: 'approve',
  nodes: { approve: { type: 'human.task', role: 'financeiro', decisions: ['approved'], routes: { approved: 'pay' }, due: 'P1D' },
    pay: { type: 'connector.call', capability: 'object.transition', routes: { ok: 'end', unknown: 'end', denied: 'end' } },
    end: { type: 'conclusion', outcome: 'paid' } } }

/** A form held in state, as the part editor holds it; `seen` gets each value it is changed to. */
function Held<T>({ initial, seen, children }: { initial: T; seen: (value: T) => void; children: (value: T, change: (value: T) => void) => ReactNode }) {
  const [value, setValue] = useState(initial)
  return <>{children(value, next => { seen(next); setValue(next) })}</>
}
function held<T>(initial: T, form: (value: T, change: (value: T) => void) => ReactNode) {
  const seen = vi.fn<(value: T) => void>()
  render(<LocaleProvider><Held initial={initial} seen={seen}>{form}</Held></LocaleProvider>)
  return () => seen.mock.calls.at(-1)?.[0] as T
}

afterEach(cleanup)

describe('template part forms (WB3)', () => {
  it('declares a type: an attribute added, a key renamed when left, a choice with its values', () => {
    const last = held<Ontology>({ types: { invoice: { attributes: { amount: { range: 'money', required: true } } } } },
      (value, change) => <OntologyForm value={value} palette={PALETTE} onChange={change} />)
    fireEvent.click(screen.getByRole('button', { name: 'Incluir atributo' }))
    const key = screen.getAllByLabelText('Nome').at(-1) as HTMLInputElement
    fireEvent.change(key, { target: { value: 'status' } })
    expect(Object.keys(last().types!.invoice.attributes)).toEqual(['amount', 'attribute'])  // not yet: typing does not move the row
    fireEvent.blur(key)
    fireEvent.change(screen.getAllByLabelText('Tipo do valor').at(-1)!, { target: { value: 'choice' } })
    fireEvent.change(screen.getByLabelText('Opções (separadas por vírgula)'), { target: { value: 'open, closed' } })
    fireEvent.blur(screen.getByLabelText('Opções (separadas por vírgula)'))
    expect(last().types!.invoice.attributes.status).toEqual({ range: 'choice', values: ['open', 'closed'] })
    expect(screen.getAllByRole('option', { name: 'ref<entry>' }).length).toBeGreaterThan(0)  // kernel types to refer to
  })

  it('declares a choice list for classifying messages, each option with what it means (MS3)', () => {
    const last = held<Ontology>({}, (value, change) => <OntologyForm value={value} palette={PALETTE} onChange={change} />)
    fireEvent.click(screen.getByRole('button', { name: 'Incluir lista de opções' }))
    const meaning = screen.getAllByLabelText('O que significa (lido pelo modelo)')[0]
    fireEvent.change(meaning, { target: { value: 'Uma nota fiscal a pagar' } })
    fireEvent.blur(meaning)
    fireEvent.click(screen.getByRole('button', { name: 'Incluir opção' }))
    expect(last().choices).toEqual({ list: { values: { first: 'Uma nota fiscal a pagar', second: '', value: '' } } })
  })

  it('writes a policy from closed choices: what it guards, the approvals and when', () => {
    const last = held<Policies>({ parameters: { large_amount: { range: 'money', default: '5000.00' } } },
      (value, change) => <PoliciesForm value={value} palette={PALETTE} onChange={change} />)
    fireEvent.click(screen.getByRole('button', { name: 'Incluir política' }))
    fireEvent.change(screen.getByLabelText('Tipo'), { target: { value: 'invoice' } })
    fireEvent.change(screen.getByLabelText('Para a situação'), { target: { value: 'approved' } })
    fireEvent.click(screen.getByLabelText('Nunca por quem criou'))
    fireEvent.change(screen.getByLabelText('Condição sobre'), { target: { value: 'attribute' } })
    fireEvent.change(screen.getByLabelText('Comparação'), { target: { value: 'gt' } })
    fireEvent.change(screen.getByLabelText('Valor (ou param.nome)'), { target: { value: 'param.large_amount' } })
    expect(last().policies).toEqual([{ id: 'policy', requires: { approvals: 2, separate_from: ['creator'] },
      on: { action: 'object.transition', type: 'invoice', to_state: 'approved' }, when: { attribute: 'amount', gt: 'param.large_amount' } }])
  })

  it('plans a case: a trigger on an object state starting a flow, and the milestone that closes it', () => {
    const last = held<Plan>({}, (value, change) => <PlanForm value={value} palette={PALETTE} onChange={change} />)
    fireEvent.click(screen.getByRole('button', { name: 'Incluir gatilho' }))
    fireEvent.change(screen.getByLabelText('Situação'), { target: { value: 'approved' } })
    fireEvent.click(screen.getByRole('button', { name: 'Incluir marco' }))
    fireEvent.change(screen.getByLabelText('O caso fecha no marco'), { target: { value: 'milestone' } })
    expect(last()).toEqual({ triggers: [{ id: 'trigger', on: { type: 'invoice', state: 'approved' }, start: 'invoice_watch' }],
      milestones: { milestone: { type: 'invoice', state: 'received' } }, closes_when: 'milestone' })
  })

  it('seats the steps on desks, by dragging one onto a desk or picking it, one desk per step', () => {
    const last = held<Office>({ columns: 2, desks: [{ key: 'reading', title: 'Leitura', nodes: ['approve'] }, { key: 'paying', title: 'Pagamentos', nodes: [] }] },
      (value, change) => <OfficeForm value={value} steps={['approve', 'pay', 'end']} palette={PALETTE} onChange={change} />)
    const free = within(screen.getByRole('list', { name: 'Passos sem mesa' }))
    expect(free.getAllByRole('listitem').map(item => item.textContent)).toEqual(['pay', 'end'])
    const paying = screen.getByRole('region', { name: 'Pagamentos' })
    fireEvent.drop(paying, { dataTransfer: { getData: () => 'pay', types: ['application/x-andar42-step'] } })
    fireEvent.drop(paying, { dataTransfer: { getData: () => 'approve', types: ['application/x-andar42-step'] } })
    fireEvent.change(within(screen.getByRole('region', { name: 'Leitura' })).getByLabelText('Incluir passo'), { target: { value: 'end' } })
    expect(last().desks!.map(desk => desk.nodes)).toEqual([['end'], ['pay', 'approve']])
    expect(screen.getByText('Todos os passos estão numa mesa.')).toBeTruthy()
  })

  it('lists the words missing in some language first, with the sentence each phrase makes', () => {
    held<Vocabulary>({ terms: { nota: { 'pt-BR': 'a nota', 'en-US': 'the invoice' }, fornecedor: { 'pt-BR': 'o fornecedor' } },
      flows: { invoice_watch: { nodes: { pay: { term: 'nota', phrase: { 'pt-BR': 'pagou a nota', 'en-US': 'paid the invoice' } } } } } },
    (value, change) => <WordsForm value={value} flows={{ invoice_watch: FLOW }} palette={PALETTE} onChange={change} />)
    expect(screen.getByRole('note').textContent).toContain('term.fornecedor, function.financeiro, decision.approved')
    expect(screen.getAllByLabelText('Chave').map(input => (input as HTMLInputElement).value)).toEqual(['fornecedor', 'nota'])
    expect(screen.getByText('Como o evento fica: Ana pagou a nota')).toBeTruthy()
  })

  it('marks a settings section a step reads and the template lacks, and adds it with what it starts from', () => {
    const palette: Palette = { ...PALETTE, capabilities: [...PALETTE.capabilities,
      { key: 'draft.write', system: 'docs', protected: false, parameters: [], settings: ['drafting'] }] }
    const flow: FlowContent = { ...FLOW, nodes: { ...FLOW.nodes, pay: { ...FLOW.nodes.pay, capability: 'draft.write' } } }
    const last = held<Settings>({ key: 'contas', version: '1', name: 'Contas', link: { reference_pattern: 'NF-\\d+' } },
      (value, change) => <SettingsForm value={value} flows={{ invoice_watch: flow }} palette={palette} onChange={change} />)
    expect(screen.getByText('Falta esta seção, e estes passos a leem: invoice_watch.pay')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Incluir Rascunho e resposta' }))
    fireEvent.change(screen.getByLabelText('Assunto da resposta'), { target: { value: 'Re: {subject} (nota)' } })
    expect(last().drafting).toMatchObject({ template_setting: 'draft_template_document_id', subject: 'Re: {subject} (nota)' })
    expect(screen.getByText('Lida pelos passos: invoice_watch.pay')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Remover Ligação com um caso' })).toBeNull()  // every template has it
  })

  it('names where a step acts once, or once in each system its action touches', () => {
    const palette: Palette = { ...PALETTE, capabilities: [{ key: 'object.transition', system: 'drive', protected: false, parameters: [],
      touches: [{ system: 'drive', access: 'read' }, { system: 'model', access: 'read' }] }] }
    const last = held<Vocabulary>({ terms: { pasta: { 'pt-BR': 'a pasta', 'en-US': 'the folder' }, modelo: { 'pt-BR': 'o modelo', 'en-US': 'the model' } },
      flows: { invoice_watch: { nodes: { pay: { where: 'pasta' } } } } },
    (value, change) => <WordsForm value={value} flows={{ invoice_watch: FLOW }} palette={palette} onChange={change} />)
    fireEvent.click(screen.getByLabelText('Um lugar em cada sistema'))
    expect(last().flows!.invoice_watch.nodes!.pay.where).toEqual({ drive: 'pasta', model: 'pasta' })
    fireEvent.change(screen.getByLabelText('Onde age · Modelo de IA'), { target: { value: 'modelo' } })
    expect(last().flows!.invoice_watch.nodes!.pay.where).toEqual({ drive: 'pasta', model: 'modelo' })
    fireEvent.click(screen.getByLabelText('Um lugar em cada sistema'))
    expect(last().flows!.invoice_watch.nodes!.pay.where).toBe('pasta')
  })

  it('saves a part from its form without the fields left empty, and keeps the YAML view until it is saved', async () => {
    const onSave = vi.fn(async () => true)
    render(<LocaleProvider><PartEditor path="plan.yaml" label="Plano" file={undefined} problems={[]} palette={PALETTE} flows={{}} onSave={onSave} /></LocaleProvider>)
    expect(screen.getByText('(ainda não existe: salve para criar)')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Incluir marco' }))
    expect((screen.getByRole('tab', { name: 'YAML' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))
    expect(onSave).toHaveBeenCalledWith({ content: { milestones: { milestone: { type: 'invoice', state: 'received' } } } })
  })
})
